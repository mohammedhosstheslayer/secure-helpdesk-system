"""Behaviour when the database fails while a change is being saved.

Failures are injected into db.session.commit() after the pending SQL has been
sent, so the data is only safe if the application really rolls back.
"""
import logging
from contextlib import contextmanager
from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from models import db as _db, Comment, Ticket, User

SAFE_MESSAGE = b'An unexpected error occurred. Please try again.'
INTERNAL_DETAIL = 'internal-detail-disk-failure'


@contextmanager
def failing_commit():
    def fail():
        _db.session.flush()
        raise OperationalError('SELECT internal_sql', {}, Exception(INTERNAL_DETAIL))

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
    assert response.status_code == 200
    assert SAFE_MESSAGE in response.data
    assert b'successful' not in response.data
    for detail in (INTERNAL_DETAIL, 'internal_sql', 'OperationalError', 'Traceback'):
        assert detail.encode() not in response.data

    assert _snapshot() == before

    errors = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(errors) == 1
    assert errors[0].getMessage().startswith('[DB]')
    assert INTERNAL_DETAIL in str(errors[0].exc_info[1])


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
    _assert_handled(response, before, caplog)

    # The same request then succeeds, so the failure left the session usable.
    response = role_client.post(url, data=data, follow_redirects=True)
    assert b'successfully' in response.data
    assert _snapshot() != before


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


def test_registration_failure_is_rolled_back(client, role, caplog):
    before = _snapshot()
    with failing_commit():
        response = client.post(f'/register/{role}', data=REGISTRATION)
    _assert_handled(response, before, caplog)
    assert REGISTRATION['password'].encode() not in response.data
    assert REGISTRATION['password'] not in caplog.text

    client.post(f'/register/{role}', data=REGISTRATION)
    assert User.query.one().role == role.title()


@pytest.fixture()
def lost_registration_race(client, role, user_id, caplog):
    """Another request takes the username after the duplicate check has passed,
    so the database's own unique constraint rejects the new account."""
    with patch('routes.auth._is_taken', return_value=False):
        return client.post(f'/register/{role}', data={**REGISTRATION, 'username': 'testuser'})


def test_unique_constraint_backs_up_the_duplicate_check(lost_registration_race, user_id):
    assert SAFE_MESSAGE in lost_registration_race.data
    assert b'UNIQUE constraint' not in lost_registration_race.data
    assert [u.id for u in User.query.all()] == [user_id]


@pytest.mark.xfail(strict=True, reason=(
    'Known defect: SQLAlchemy adds the statement parameters, including the '
    'password hash, to the logged exception'))
def test_registration_failure_does_not_log_password_hash(lost_registration_race, caplog):
    assert '[DB]' in caplog.text
    assert 'scrypt:' not in caplog.text
