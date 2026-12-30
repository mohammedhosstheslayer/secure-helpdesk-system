"""Create or upgrade the database. Used only by the `flask setup-db` command."""
import os

import click
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask import current_app
from flask_migrate import stamp, upgrade
from sqlalchemy import inspect

from models import Category, db

DEFAULT_CATEGORIES = ['Software', 'Hardware', 'Network', 'Account', 'Other']

LATEST = 'c3d4e5f6a7b8'

_SHORT_PASSWORD = ('modify_type', 'user', 'password')
_BEFORE_CREATED_BY = {('add_column', 'ticket', 'created_by'),
                      ('modify_nullable', 'comment', 'created_at')}

# How each known version of the database differs from the current models. Earlier
# versions of the app created tables without recording a migration, so this is how
# their version is recognised. Update it whenever a migration is added.
KNOWN_SCHEMAS = [
    (LATEST, set()),
    ('a799db9efe81', {_SHORT_PASSWORD}),
    ('5f2c8d1e7b90', _BEFORE_CREATED_BY | {_SHORT_PASSWORD}),
    # The app used to widen the password column itself, on PostgreSQL only.
    ('5f2c8d1e7b90', _BEFORE_CREATED_BY),
]


def seed_default_categories():
    """Insert any missing default categories. Safe to call repeatedly."""
    for name in DEFAULT_CATEGORIES:
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name))
    db.session.commit()


def _is_leftover(table_name):
    """A failed SQLite migration can leave its own temporary table behind."""
    return table_name.startswith('_alembic_tmp_')


def _find_differences(connection, tables):
    """Return how the database differs from the models, without changing it."""
    found = set()
    for change in compare_metadata(MigrationContext.configure(connection), db.metadata):
        # Changes to one column are grouped in a list.
        for kind, *details in change if isinstance(change, list) else [change]:
            if kind.startswith('modify_'):
                found.add((kind, details[1], details[2]))
            elif kind.endswith('_column'):
                found.add((kind, details[1], details[2].name))
            elif not (kind == 'remove_table' and _is_leftover(details[0].name)):
                table = getattr(details[0], 'table', details[0])
                found.add((kind, table.name))

    # Alembic does not compare primary keys.
    inspector = inspect(connection)
    for name in tables & set(db.metadata.tables):
        if inspector.get_pk_constraint(name)['constrained_columns'] != ['id']:
            found.add(('add_primary_key', name))
    return found


def _identify(connection):
    """Return (recorded revision, actual revision), each None if there is none.

    Stops if the tables do not exactly match a known version of the database.
    """
    recorded = MigrationContext.configure(connection).get_current_revision()
    tables = {name for name in inspect(connection).get_table_names()
              if name != 'alembic_version' and not _is_leftover(name)}
    if not tables and not recorded:
        return None, None

    differences = _find_differences(connection, tables)
    actual = next((revision for revision, expected in KNOWN_SCHEMAS
                   if differences == expected), None)
    if actual is None or recorded not in (None, actual):
        details = '; '.join(sorted(' '.join(item) for item in differences)) or 'none'
        raise click.ClickException(
            'The database does not match a known version, so nothing was changed.\n'
            f'Recorded version: {recorded or "none"}. '
            f'Differences from the current version: {details}.')
    return recorded, actual


def setup_database(backed_up=False):
    """Create or upgrade the tables, then add any missing default categories."""
    migrations = os.path.join(current_app.root_path, 'migrations')
    with db.engine.connect() as connection:
        recorded, actual = _identify(connection)

    if actual not in (None, LATEST) and not backed_up:
        raise click.ClickException(
            'This database needs an upgrade, so nothing was changed. Back it up, '
            'then run: flask setup-db --backed-up')
    if actual and not recorded:
        stamp(directory=migrations, revision=actual)
    if actual != LATEST:
        upgrade(directory=migrations)
    seed_default_categories()
