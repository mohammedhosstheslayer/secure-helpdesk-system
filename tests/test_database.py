"""Database-level integrity tests: these bypass the routes and forms."""
import logging.config
from unittest.mock import Mock

import pytest
from flask_migrate import stamp, upgrade
from sqlalchemy import delete, event, insert, text, update
from sqlalchemy.exc import IntegrityError

from app import create_app
from models import db as _db, Category, Comment, Ticket, User, enable_sqlite_foreign_keys
from tests.conftest import TestingConfig
from utils.db_setup import seed_default_categories

MISSING_ID = 9999


@pytest.fixture()
def file_db_app(tmp_path):
    """App on a temporary SQLite file, which uses a real connection pool."""
    class FileDatabaseConfig(TestingConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
        SQLALCHEMY_ENGINE_OPTIONS = {}

    application = create_app(FileDatabaseConfig)
    with application.app_context():
        _db.create_all()
        seed_default_categories()
        yield application
        _db.session.remove()
        _db.engine.dispose()


def _foreign_keys_enabled(connection):
    return connection.execute(text('PRAGMA foreign_keys')).scalar() == 1


def _assert_rejected(statement):
    with pytest.raises(IntegrityError, match='FOREIGN KEY constraint failed'):
        _db.session.execute(statement)
    _db.session.rollback()


# ── Enforcement is active on every SQLite connection ───────────────────────────

def test_foreign_keys_enabled_on_every_pooled_connection(file_db_app):
    with _db.engine.connect() as first, _db.engine.connect() as second:
        assert _foreign_keys_enabled(first)
        assert _foreign_keys_enabled(second)


def test_listener_leaves_other_databases_alone():
    """PostgreSQL enforces foreign keys itself and has no PRAGMA statement."""
    other_connection = Mock()
    enable_sqlite_foreign_keys(other_connection, None)
    assert other_connection.mock_calls == []


def test_request_succeeds_after_the_server_drops_an_idle_connection(file_db_app):
    """Neon closes connections after a few idle minutes; the pool still holds them."""
    opened = []
    _db.engine.dispose()
    event.listen(_db.engine, 'connect', lambda connection, _record: opened.append(connection))
    # Without this, test mode re-raises errors instead of showing the 500 page.
    file_db_app.config['PROPAGATE_EXCEPTIONS'] = False
    client = file_db_app.test_client()
    login = {'username': 'nobody', 'password': 'WrongPass1!'}

    assert client.post('/login/user', data=login).status_code == 200
    _db.session.remove()
    assert len(opened) == 1
    opened[0].close()
    assert client.post('/login/user', data=login).status_code == 200
    assert len(opened) == 2


# ── Invalid references are rejected ────────────────────────────────────────────

@pytest.mark.parametrize('column', ['user_id', 'category_id'])
def test_ticket_with_missing_parent_rejected(app, user_id, category_id, column):
    values = {
        'title': 'Orphan Ticket',
        'description': 'References a row that does not exist.',
        'user_id': user_id,
        'category_id': category_id,
    }
    values[column] = MISSING_ID
    _assert_rejected(insert(Ticket).values(**values))
    assert Ticket.query.count() == 0


@pytest.mark.parametrize('column', ['user_id', 'ticket_id'])
def test_comment_with_missing_parent_rejected(app, user_id, ticket_id, column):
    values = {'content': 'Orphan comment', 'user_id': user_id, 'ticket_id': ticket_id}
    values[column] = MISSING_ID
    _assert_rejected(insert(Comment).values(**values))
    assert Comment.query.count() == 0


def test_ticket_update_to_missing_category_rejected(app, ticket_id, category_id):
    _assert_rejected(
        update(Ticket).where(Ticket.id == ticket_id).values(category_id=MISSING_ID))
    assert _db.session.get(Ticket, ticket_id).category_id == category_id


@pytest.mark.parametrize('model', [User, Category])
def test_parent_of_existing_ticket_cannot_be_deleted(app, ticket_id, model):
    ticket = _db.session.get(Ticket, ticket_id)
    parent_id = ticket.user_id if model is User else ticket.category_id
    _assert_rejected(delete(model).where(model.id == parent_id))
    assert _db.session.get(model, parent_id) is not None


# ── Valid operations still work ────────────────────────────────────────────────

def test_valid_records_are_stored_and_retrieved(app):
    category = Category(name='Printing')
    user = User(username='dbuser', email='db@example.com', password='hash', role='User')
    ticket = Ticket(title='Valid Ticket', description='A valid description.',
                    user=user, category=category)
    ticket.comments.append(Comment(content='Valid comment', user=user))
    _db.session.add(ticket)
    _db.session.commit()
    _db.session.expire_all()

    stored = Ticket.query.filter_by(title='Valid Ticket').one()
    assert stored.user.username == 'dbuser'
    assert stored.category.name == 'Printing'
    assert [c.content for c in stored.comments] == ['Valid comment']


def test_deleting_ticket_removes_only_its_comments(app, ticket_id, user_id, category_id):
    _db.session.add(Comment(content='A comment', user_id=user_id, ticket_id=ticket_id))
    _db.session.commit()

    _db.session.delete(_db.session.get(Ticket, ticket_id))
    _db.session.commit()

    assert Comment.query.count() == 0
    assert _db.session.get(User, user_id) is not None
    assert _db.session.get(Category, category_id) is not None


# ── Migrations ─────────────────────────────────────────────────────────────────

def test_migration_preserves_related_rows_and_enforcement(file_db_app, monkeypatch):
    """The password migration rebuilds the user table while tickets reference it."""
    # Alembic's logging setup would otherwise disable the app logger for later tests.
    monkeypatch.setattr(logging.config, 'fileConfig', lambda *args, **kwargs: None)

    user = User(username='dbuser', email='db@example.com', password='hash', role='User')
    ticket = Ticket(title='Valid Ticket', description='A valid description.',
                    user=user, category=Category.query.first())
    ticket.comments.append(Comment(content='Valid comment', user=user))
    _db.session.add(ticket)
    _db.session.commit()
    _db.session.remove()

    migrations_dir = f'{file_db_app.root_path}/migrations'
    stamp(directory=migrations_dir, revision='a799db9efe81')
    upgrade(directory=migrations_dir)

    with _db.engine.connect() as connection:
        version = connection.execute(text('SELECT version_num FROM alembic_version')).scalar()
        assert version == 'c3d4e5f6a7b8'
        assert _foreign_keys_enabled(connection)
        assert connection.execute(text('PRAGMA foreign_key_check')).all() == []
    assert Ticket.query.one().user.username == 'dbuser'
    assert Comment.query.count() == 1
