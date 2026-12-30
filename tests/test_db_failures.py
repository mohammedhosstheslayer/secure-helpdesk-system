"""Behaviour when the database fails while a change is being saved.

Failures are injected into db.session.commit() after the pending SQL has been
sent, so the data is only safe if the application really rolls back.
"""
import logging
import re
from contextlib import contextmanager
from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError

from app import create_app
from config import Config
from models import db as _db, Comment, Ticket, User

SAFE_MESSAGE = b'An unexpected error occurred. Please try again.'
INTERNAL_DETAIL = 'internal-detail-disk-failure'


@contextmanager
def failing_commit(error=None):
    error = error or OperationalError('SELECT internal_sql', {}, Exception(INTERNAL_DETAIL))

    def fail():
        _db.session.flush()
        raise error

    with patch.object(_db.session, 'commit', side_effect=fail) as commit:
        yield
    commit.assert_called_once()


def _snapshot():
    """Every stored row. Runs in the request's own session, so changes that were
    sent to the database but not rolled back would show up here."""
    return {
        model.__name__: _db.session.execute(
            select(*model.__table__.columns).order_by(model.id)).all()
        for model in (User, Ticket, Comment)
    }


def _assert_handled(response, before, caplog):
    """Check the response and stored data, and return the one logged error."""
    assert response.status_code == 200
    assert SAFE_MESSAGE in response.data
    assert b'successful' not in response.data
    for detail in (INTERNAL_DETAIL, 'internal_sql', 'OperationalError', 'Traceback'):
        assert detail.encode() not in response.data

    assert _snapshot() == before

    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert errors[0].getMessage().startswith('[DB]')
    return errors[0]


# ── Tickets ────────────────────────────────────────────────────────────────────

@pytest.fixture()
def commented_ticket_id(ticket_id, user_id):
    _db.session.add(Comment(content='Existing comment', user_id=user_id, ticket_id=ticket_id))
    _db.session.commit()
    return ticket_id


def _request(role, operation, ticket_id, category_id):
    """Return the URL and valid form data for an operation."""
    if operation == 'create':
        return f'/{role}/create_ticket', {
            'title': 'New Ticket', 'description': 'A valid description.',
            'status': 'Open', 'category_id': category_id}
    data = {'action': operation, 'ticket_id': ticket_id}
    if operation == 'update':
        data.update(title='Changed Title', description='A changed description.',
                    category_id=category_id + 1, status='Closed')
    elif operation == 'add_comment':
        data['content'] = 'New comment'
    return f'/{role}/dashboard', data


@pytest.mark.parametrize('operation', ['create', 'update', 'delete', 'add_comment'])
def test_ticket_operation_failure_is_rolled_back(
        role_client, role, commented_ticket_id, category_id, caplog, operation):
    url, data = _request(role, operation, commented_ticket_id, category_id)
    before = _snapshot()
    caplog.clear()

    with failing_commit():
        response = role_client.post(url, data=data, follow_redirects=True)
    logged = _assert_handled(response, before, caplog)
    assert 'type=OperationalError/Exception' in logged.getMessage()
    assert f'{role}=' in logged.getMessage()
    assert INTERNAL_DETAIL not in caplog.text

    # The same request then succeeds, so the failure left the session usable.
    response = role_client.post(url, data=data, follow_redirects=True)
    assert b'successfully' in response.data
    assert _snapshot() != before


@pytest.mark.parametrize('operation', ['create', 'update', 'delete', 'add_comment'])
def test_ticket_text_quoted_by_the_database_driver_is_not_logged(
        role_client, role, commented_ticket_id, category_id, caplog, operation):
    url, data = _request(role, operation, commented_ticket_id, category_id)
    error = IntegrityError('INSERT', {}, Exception(
        'Failing row contains (New Ticket, Changed Title, Test Ticket, New comment).'))
    caplog.clear()
    with failing_commit(error):
        role_client.post(url, data=data)
    assert '[DB]' in caplog.text
    for text in ('Failing row', 'New Ticket', 'Changed Title', 'Test Ticket', 'New comment'):
        assert text not in caplog.text


def test_failed_creation_keeps_the_submitted_text(role_client, role, category_id):
    url, data = _request(role, 'create', None, category_id)
    with failing_commit():
        response = role_client.post(url, data=data)
    assert b'value="New Ticket"' in response.data
    assert b'A valid description.' in response.data


# ── Registration ───────────────────────────────────────────────────────────────

REGISTRATION = {
    'username': 'newperson',
    'email': 'newperson@example.com',
    'password': 'StrongPass1!',
    'registration_code': 'test-admin-code',  # ignored by the user form
}


def _assert_log_is_safe(caplog):
    """caplog.text is the formatted output, so it includes any traceback."""
    assert '[DB]' in caplog.text
    for value in (REGISTRATION['email'], REGISTRATION['password'], 'scrypt:',
                  '[parameters:', INTERNAL_DETAIL):
        # The value is left out of the failure output on purpose.
        assert (value in caplog.text) is False, 'sensitive value found in the log'


def test_registration_failure_is_rolled_back(client, role, caplog):
    before = _snapshot()
    with failing_commit():
        response = client.post(f'/register/{role}', data=REGISTRATION)
    logged = _assert_handled(response, before, caplog)
    assert 'type=OperationalError/Exception' in logged.getMessage()
    assert REGISTRATION['password'].encode() not in response.data
    _assert_log_is_safe(caplog)

    client.post(f'/register/{role}', data=REGISTRATION)
    assert User.query.one().role == role.title()


def _lose_registration_race(client, role):
    """Another request takes the username after the duplicate check has passed,
    so the database's own unique constraint rejects the new account.

    Not a fixture, because caplog.text leaves out anything logged during setup.
    """
    with patch('routes.auth._is_taken', return_value=False):
        return client.post(f'/register/{role}', data={**REGISTRATION, 'username': 'testuser'})


def test_unique_constraint_backs_up_the_duplicate_check(client, role, user_id):
    response = _lose_registration_race(client, role)
    assert SAFE_MESSAGE in response.data
    assert b'UNIQUE constraint' not in response.data
    assert [u.id for u in User.query.all()] == [user_id]


def test_registration_failure_does_not_log_password_hash(client, role, user_id, caplog):
    _lose_registration_race(client, role)
    _assert_log_is_safe(caplog)
    # Enough detail remains to diagnose the problem.
    assert f'{role.title()} registration DB error: user=testuser' in caplog.text
    assert 'type=IntegrityError/IntegrityError code=SQLITE_CONSTRAINT_UNIQUE' in caplog.text
    assert re.search(rf'routes/auth\.py:\d+ in {role}_register\b', caplog.text)
    assert 'db.session.commit()' not in caplog.text


def test_values_quoted_by_the_database_driver_are_not_logged(client, role, caplog):
    """PostgreSQL quotes values in its own messages, which hide_parameters cannot remove."""
    class DriverError(Exception):
        pgcode = '23505'

    error = IntegrityError('INSERT', {}, DriverError(
        f"DETAIL: Key (email)=({REGISTRATION['email']}) already exists. "
        'Failing row contains (scrypt:synthetic-hash).'), hide_parameters=True)
    with failing_commit(error):
        response = client.post(f'/register/{role}', data=REGISTRATION)
    assert SAFE_MESSAGE in response.data
    assert User.query.count() == 0
    _assert_log_is_safe(caplog)
    assert 'type=IntegrityError/DriverError code=23505' in caplog.text


# ── SQL parameters are hidden on every engine ──────────────────────────────────

class DefaultOptionsConfig(Config):
    """The real configuration, with only the database location replaced."""
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'


class CustomOptionsConfig(DefaultOptionsConfig):
    SQLALCHEMY_ENGINE_OPTIONS = {'connect_args': {'check_same_thread': False}}


@pytest.mark.parametrize('config', [DefaultOptionsConfig, CustomOptionsConfig])
def test_sql_parameters_are_hidden(config):
    with create_app(config).app_context():
        _db.create_all()
        _db.session.add(Ticket(title='private-title', description='private-text',
                               user_id=9999, category_id=9999))
        with pytest.raises(IntegrityError) as caught:
            _db.session.commit()
        _db.session.rollback()
    assert 'private-' not in str(caught.value)
    assert 'hide_parameters=True' in str(caught.value)
