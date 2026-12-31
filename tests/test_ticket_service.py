"""Ticket service tests: these call the service directly, without HTTP requests."""
import pytest

from models import db as _db, Category, Ticket, User
from services.tickets import TicketError, create_ticket, update_ticket


@pytest.fixture()
def ticket(ticket_id):
    return _db.session.get(Ticket, ticket_id)


VALID = {'title': 'Valid Title', 'description': 'A valid description.', 'status': 'Closed'}


@pytest.mark.parametrize('invalid, message', [
    ({'title': 'ab'}, 'Title must be between 3 and 100 characters.'),
    ({'description': 'too short'}, 'Description must be at least 10 characters.'),
    ({'title': ''}, 'Title must be between 3 and 100 characters.'),
    ({'description': ''}, 'Description must be at least 10 characters.'),
    ({'status': 'Hacked'}, 'Invalid status value.'),
    ({'category_id': '9999'}, 'Please select a valid category.'),
])
def test_rejected_update_never_touches_the_ticket(ticket, caplog, invalid, message):
    """One invalid field among valid ones must leave the object itself unchanged."""
    with pytest.raises(TicketError) as refused:
        update_ticket(ticket.user, ticket, Category.query.all(), **{**VALID, **invalid})
    assert str(refused.value) == message
    assert not _db.session.is_modified(ticket)
    assert (ticket.title, ticket.status) == ('Test Ticket', 'Open')
    assert '[VALIDATION]' in caplog.text


def test_update_without_fields_reports_no_change(ticket):
    assert update_ticket(ticket.user, ticket, Category.query.all()) is False


@pytest.mark.parametrize('account', ['user_id', 'admin_id'])
def test_new_ticket_defaults_to_open_and_belongs_to_its_creator(request, category_id, account):
    actor = _db.session.get(User, request.getfixturevalue(account))
    ticket = create_ticket(actor, 'New Ticket', 'A valid description.', category_id)
    assert (ticket.status, ticket.user_id, ticket.created_by) == (
        'Open', actor.id, actor.role.lower())
