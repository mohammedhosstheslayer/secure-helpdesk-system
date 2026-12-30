"""Creating and upgrading the database with migrations and `flask setup-db`.

Every database here is a temporary SQLite file. Results are read with sqlite3
directly, so they do not depend on the code being tested.
"""
import logging.config
import os
import sqlite3
import subprocess
import sys
from contextlib import closing

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.exc import IntegrityError

from app import create_app
from config import Config, database_url
from models import Ticket, db
from tests.conftest import TestingConfig
from utils.db_setup import DEFAULT_CATEGORIES, KNOWN_SCHEMAS, LATEST

BASELINE, CREATED_BY = '5f2c8d1e7b90', 'a799db9efe81'
TABLES = {'user', 'category', 'ticket', 'comment'}
PASSWORD_HASH = 'scrypt:' + 'x' * 155  # as long as a real one


class Database:
    """A temporary database file, with the app's commands run against it."""

    def __init__(self, path):
        self.path = path
        self.app = create_app(type('SetupConfig', (TestingConfig,), {
            'SQLALCHEMY_DATABASE_URI': f'sqlite:///{path.as_posix()}',
            'SQLALCHEMY_ENGINE_OPTIONS': {}}))

    def run(self, *args):
        result = self.app.test_cli_runner().invoke(args=args)
        self.close()
        return result

    def succeed(self, *args):
        result = self.run(*args)
        assert result.exit_code == 0, result.output

    def migrate(self, *args):
        return self.run('db', *args, '-d', f'{self.app.root_path}/migrations')

    def close(self):
        with self.app.app_context():
            db.engine.dispose()

    def sql(self, statement, *values):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            return connection.execute(statement, values).fetchall()

    def tables(self):
        return {name for name, in self.sql(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}

    def version(self):
        return self.sql('SELECT version_num FROM alembic_version')

    def records(self):
        """Everything stored, leaving out the column that one migration adds."""
        return [self.sql(f'SELECT {columns} FROM "{table}" ORDER BY id') for table, columns in {
            'user': 'id, username, email, password, role',
            'category': 'id, name',
            'ticket': 'id, title, description, status, created_at, user_id, category_id',
            'comment': 'id, content, created_at, user_id, ticket_id'}.items()]

    def contents(self):
        """The full schema and data, to show that nothing at all has changed."""
        with closing(sqlite3.connect(self.path)) as connection:
            return list(connection.iterdump())

    def differences_from_models(self):
        with self.app.app_context(), db.engine.connect() as connection:
            return compare_metadata(MigrationContext.configure(connection), db.metadata)


@pytest.fixture()
def database(tmp_path, monkeypatch):
    # Alembic's logging setup would otherwise disable the app logger for later tests.
    monkeypatch.setattr(logging.config, 'fileConfig', lambda *args, **kwargs: None)
    new_database = Database(tmp_path / 'test.db')
    yield new_database
    new_database.close()


def _add_records(database):
    # Category IDs that a fresh setup would not choose.
    for number, name in enumerate(DEFAULT_CATEGORIES + ['Custom'], start=11):
        database.sql('INSERT INTO category VALUES (?, ?)', number, name)
    database.sql('INSERT INTO user VALUES (7, ?, ?, ?, ?)',
                 'tester', 'tester@example.com', PASSWORD_HASH, 'User')
    database.sql('INSERT INTO ticket (id, title, description, status, created_at, user_id, '
                 "category_id) VALUES (5, 'A ticket', 'Made-up text', 'Closed', "
                 "'2026-01-02 03:04:05', 7, 16)")
    database.sql("INSERT INTO comment VALUES (3, 'A remark', '2026-01-02 03:04:06', 7, 5)")


def _make_startup_database(database):
    """As made by earlier versions of the app, which recorded no migration."""
    with database.app.app_context():
        db.create_all()
    database.close()


def _make_legacy(database, revision, recorded):
    assert database.migrate('upgrade', revision).exit_code == 0
    if not recorded:
        database.sql('DROP TABLE alembic_version')
    _add_records(database)


# ── New databases ──────────────────────────────────────────────────────────────

def test_migrations_form_one_line_and_are_all_recognised(database):
    scripts = ScriptDirectory(f'{database.app.root_path}/migrations')
    history = [script.revision for script in scripts.walk_revisions()]
    assert history == [LATEST, CREATED_BY, BASELINE]
    assert scripts.get_heads() == [LATEST] and scripts.get_bases() == [BASELINE]
    # setup-db refuses a version it does not know, so new migrations must be added.
    assert {revision for revision, _ in KNOWN_SCHEMAS} == set(history)


def test_migrations_build_the_same_tables_as_the_models(database, tmp_path):
    assert database.migrate('upgrade').exit_code == 0
    assert database.tables() == TABLES | {'alembic_version'}
    assert database.differences_from_models() == []

    from_models = Database(tmp_path / 'models.db')
    _make_startup_database(from_models)
    for table in TABLES:
        for pragma in ('table_info', 'foreign_key_list', 'index_list'):
            query = f'SELECT * FROM pragma_{pragma}(?)'
            # The order of columns and keys may differ, so leave out their positions.
            built, expected = ({row[1:] if pragma == 'table_info' else row[2:]
                                for row in source.sql(query, table)}
                               for source in (database, from_models))
            assert built == expected, (table, pragma)


def test_commands_work_on_a_new_database_in_a_separate_process(tmp_path):
    """Importing the app used to create tables before the first migration ran."""
    path = tmp_path / 'new.db'
    # The same as the `flask` command, but without reading the developer's .env.
    run_flask = ('from unittest.mock import patch; patch("dotenv.load_dotenv").start(); '
                 'from flask.cli import main; main()')
    environment = {**os.environ, 'FLASK_APP': 'app', 'FLASK_SKIP_DOTENV': '1',
                   'DATABASE_URL': f'sqlite:///{path.as_posix()}',
                   'LOG_DIR': str(tmp_path / 'logs')}
    for command in (['db', 'upgrade'], ['setup-db']):
        result = subprocess.run([sys.executable, '-c', run_flask, *command], text=True,
                                cwd=os.path.dirname(os.path.dirname(__file__)),
                                env=environment, capture_output=True, timeout=60)
        assert result.returncode == 0, result.stderr
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute('SELECT version_num FROM alembic_version').fetchall() == [(LATEST,)]
        assert connection.execute('SELECT count(*) FROM category').fetchone() == (5,)


def test_setup_creates_everything_and_can_be_repeated(database):
    database.succeed('setup-db')
    assert database.version() == [(LATEST,)]
    assert database.differences_from_models() == []
    assert [name for name, in database.sql('SELECT name FROM category')] == DEFAULT_CATEGORIES

    before = database.contents()
    database.succeed('setup-db')
    assert database.contents() == before


def test_setup_adds_only_missing_categories(database):
    database.succeed('setup-db')
    database.sql("DELETE FROM category WHERE name = 'Network'")
    database.sql("INSERT INTO category (name) VALUES ('Custom')")
    database.succeed('setup-db')
    names = [name for name, in database.sql('SELECT name FROM category')]
    assert sorted(names) == sorted(DEFAULT_CATEGORIES + ['Custom'])


def test_app_works_after_setup_and_never_changes_the_database_itself(database):
    config = type('Again', (TestingConfig,), {
        'SQLALCHEMY_DATABASE_URI': database.app.config['SQLALCHEMY_DATABASE_URI'],
        'SQLALCHEMY_ENGINE_OPTIONS': {}})
    create_app(config)
    assert not database.path.exists()

    database.succeed('setup-db')
    before = database.contents()
    for _ in range(3):
        application = create_app(config)
    assert database.contents() == before

    client = application.test_client()
    details = {'username': 'newuser', 'email': 'new@example.com', 'password': 'StrongPass1!'}
    client.post('/register/user', data=details)
    assert client.post('/login/user', data=details).location == '/user/dashboard'
    with application.app_context():
        db.engine.dispose()


# ── Existing databases ─────────────────────────────────────────────────────────

def test_database_made_by_app_startup_only_gains_a_version(database):
    _make_startup_database(database)
    _add_records(database)
    before = database.contents()
    database.succeed('setup-db')
    assert database.version() == [(LATEST,)]
    database.sql('DROP TABLE alembic_version')
    assert database.contents() == before


@pytest.mark.parametrize('recorded', [True, False], ids=['recorded', 'unrecorded'])
@pytest.mark.parametrize('revision', [BASELINE, CREATED_BY, LATEST])
def test_older_database_is_upgraded_without_losing_records(database, revision, recorded):
    _make_legacy(database, revision, recorded)
    records = database.records()
    contents = database.contents()

    if revision != LATEST:
        refused = database.run('setup-db')
        assert refused.exit_code == 1
        assert 'Back it up' in refused.output
        assert database.contents() == contents

    database.succeed('setup-db', '--backed-up')
    assert database.records() == records
    assert database.version() == [(LATEST,)]
    assert database.differences_from_models() == []
    assert database.sql('PRAGMA foreign_key_check') == []

    # Foreign keys are still enforced on the rebuilt tables.
    with database.app.app_context():
        db.session.add(Ticket(title='Orphan', description='No such user.',
                              user_id=9999, category_id=11))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_password_already_widened_by_the_app_is_recognised(database):
    """Earlier versions widened this column at startup, without a migration."""
    _make_legacy(database, BASELINE, recorded=False)
    _alter_definition(database, 'user', 'VARCHAR(128)', 'TEXT')
    records = database.records()
    database.succeed('setup-db', '--backed-up')
    assert database.records() == records
    assert database.differences_from_models() == []


def test_database_left_by_the_failed_first_migration_is_recognised(database):
    _make_startup_database(database)
    _add_records(database)
    database.sql('CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)')
    database.sql('CREATE TABLE _alembic_tmp_comment (id INTEGER)')
    records = database.records()
    database.succeed('setup-db')
    assert database.records() == records
    assert database.version() == [(LATEST,)]


# ── Databases that must be refused ─────────────────────────────────────────────

def _alter_definition(database, table, old, new):
    """Rebuild a table with one part of its definition changed, keeping its rows."""
    (definition,), = database.sql('SELECT sql FROM sqlite_master WHERE name = ?', table)
    assert definition.count(old) == 1
    rows = database.sql(f'SELECT * FROM "{table}"')
    database.sql(f'DROP TABLE "{table}"')
    database.sql(definition.replace(old, new))
    for row in rows:
        database.sql(f'INSERT INTO "{table}" VALUES ({",".join("?" * len(row))})', *row)


@pytest.mark.parametrize('table, old, new, reported', [
    ('comment', None, None, 'add_table comment'),
    ('ticket', 'status VARCHAR(20)', 'state VARCHAR(20)', 'add_column ticket status'),
    ('ticket', 'title VARCHAR(100)', 'title VARCHAR(50)', 'modify_type ticket title'),
    ('user', 'email VARCHAR(120) NOT NULL', 'email VARCHAR(120)', 'modify_nullable user email'),
    ('user', 'UNIQUE (username)', 'CHECK (1)', 'add_constraint user'),
    ('ticket', 'FOREIGN KEY(category_id) REFERENCES category (id)', 'CHECK (1)', 'add_fk ticket'),
    ('category', 'PRIMARY KEY (id)', 'CHECK (1)', 'add_primary_key category'),
], ids=['missing-table', 'missing-column', 'type', 'nullable', 'unique', 'foreign-key',
        'primary-key'])
@pytest.mark.parametrize('recorded', [True, False], ids=['recorded', 'unrecorded'])
def test_unrecognised_database_is_refused_unchanged(
        database, table, old, new, reported, recorded):
    _make_legacy(database, LATEST, recorded)
    if old:
        _alter_definition(database, table, old, new)
    else:
        database.sql(f'DROP TABLE "{table}"')
    _assert_refused(database, reported)


def test_unrelated_database_is_refused(database):
    database.sql('CREATE TABLE something_else (id INTEGER PRIMARY KEY)')
    _assert_refused(database, 'remove_table something_else')


@pytest.mark.parametrize('version', [CREATED_BY, 'unknown'])
def test_wrongly_recorded_version_is_refused(database, version):
    _make_legacy(database, LATEST, recorded=True)
    database.sql('UPDATE alembic_version SET version_num = ?', version)
    _assert_refused(database, f'Recorded version: {version}.')


def test_recorded_version_without_tables_is_refused(database):
    database.sql('CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)')
    database.sql('INSERT INTO alembic_version VALUES (?)', LATEST)
    _assert_refused(database, 'add_table user')


def _assert_refused(database, reported):
    before = database.contents()
    result = database.run('setup-db', '--backed-up')
    assert result.exit_code == 1
    assert 'nothing was changed' in result.output
    assert reported in result.output
    assert database.contents() == before


# ── Downgrading ────────────────────────────────────────────────────────────────

def test_downgrade_keeps_records_and_never_removes_the_original_tables(database):
    _make_legacy(database, LATEST, recorded=True)
    records = database.records()

    assert database.migrate('downgrade').exit_code == 0
    assert database.version() == [(CREATED_BY,)]
    assert database.migrate('upgrade').exit_code == 0
    assert database.records() == records

    assert database.migrate('downgrade', 'base').exit_code == 1
    assert database.version() == [(BASELINE,)]
    assert database.records() == records


# ── PostgreSQL driver ──────────────────────────────────────────────────────────

@pytest.mark.parametrize('url, expected', [
    ('postgres://u:p%40ss@host:5432/name?sslmode=require',
     'postgresql+psycopg2://u:p%40ss@host:5432/name?sslmode=require'),
    ('postgresql://u:postgres://@host/name', 'postgresql+psycopg2://u:postgres://@host/name'),
    ('postgresql+psycopg2://u:p@host/name', 'postgresql+psycopg2://u:p@host/name'),
    ('postgresql+asyncpg://u:p@host/name', 'postgresql+asyncpg://u:p@host/name'),
    ('sqlite:///support.db', 'sqlite:///support.db'),
    ('sqlite:///:memory:', 'sqlite:///:memory:'),
])
def test_database_url_changes_only_the_driver(url, expected):
    assert database_url(url) == expected


@pytest.mark.parametrize('scheme', ['postgres', 'postgresql'])
def test_app_uses_the_installed_postgresql_driver(scheme):
    class PostgresConfig(Config):
        SQLALCHEMY_DATABASE_URI = database_url(f'{scheme}://u:p@db.invalid/name')

    # Creating the app must not connect, so a host that does not exist is fine.
    with create_app(PostgresConfig).app_context():
        assert db.engine.driver == 'psycopg2'
        assert db.engine.url.password == 'p'


def test_neon_connection_settings_reach_the_driver_unchanged():
    class NeonConfig(Config):
        SQLALCHEMY_DATABASE_URI = database_url(
            'postgresql://made_up:p%40ss@db.invalid/name?sslmode=require&channel_binding=require')

    with create_app(NeonConfig).app_context():
        _, settings = db.engine.dialect.create_connect_args(db.engine.url)
    assert settings == {'host': 'db.invalid', 'dbname': 'name', 'user': 'made_up',
                        'password': 'p@ss', 'sslmode': 'require', 'channel_binding': 'require'}
