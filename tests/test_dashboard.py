"""Dashboard tests: read-only ticket status and filtering by category."""
import re
from html import unescape

import pytest

from models import Category, Ticket, db

USER_WARNING = 'That category was not found. Showing all your tickets.'
ADMIN_WARNING = 'That category was not found. Showing all tickets.'

INVALID_CATEGORIES = [
    pytest.param(value, id=name) for name, value in {
        'text': 'abc', 'zero': '0', 'negative': '-1', 'decimal': '1.5',
        'nonexistent': '9999', 'sql': '1 OR 1=1', '30-digits': '9' * 30,
        # Python refuses to convert more than 4300 digits to a number.
        '5000-digits': '9' * 5000,
    }.items()
]


def _add_ticket(owner_id, category, title, status='Open'):
    ticket = Ticket(title=title, description='A made-up description.', status=status,
                    user_id=owner_id, category_id=category.id, created_by='user')
    db.session.add(ticket)
    db.session.commit()
    return ticket


@pytest.fixture()
def tickets(user_id, second_user_id):
    """Two categories hold the user's tickets; both users have one in the first."""
    software, hardware = _category('Software'), _category('Hardware')
    _add_ticket(user_id, software, 'My software ticket')
    _add_ticket(user_id, hardware, 'My hardware ticket')
    _add_ticket(second_user_id, software, 'Private software ticket')


def _category(name):
    return Category.query.filter_by(name=name).one()


def _open(client, role, **query):
    response = client.get(f'/{role}/dashboard', query_string=query)
    assert response.status_code == 200
    return unescape(response.text)


def _titles(page):
    return set(re.findall(r'name="title"[^>]*?value="([^"]*)"', page))


def _selected_filter(page):
    """Return the text of the selected filter option, or of the first by default."""
    select = re.search(r'<select id="category-filter".*?</select>', page, re.S).group()
    options = re.findall(r'<option([^>]*)>\s*(.*?)\s*</option>', select, re.S)
    selected = [text for attributes, text in options if 'selected' in attributes]
    assert len(selected) <= 1
    return selected[0] if selected else options[0][1]


# ── Status ─────────────────────────────────────────────────────────────────────

def test_each_status_is_shown_on_its_own_ticket(user_client, user_id):
    category = _category('Software')
    expected = {}
    for status in ('Open', 'In Progress', 'Closed'):
        expected[f'{status} example'] = status
        _add_ticket(user_id, category, f'{status} example', status)

    cards = _open(user_client, 'user').split('<div class="card mb-3">')[1:]
    shown = {_titles(card).pop(): re.findall(r'Status:\s*<span[^>]*>(.*?)</span>', card)
             for card in cards}
    assert shown == {title: [status] for title, status in expected.items()}


def test_user_cannot_change_status(user_client, ticket_id):
    assert 'name="status"' not in _open(user_client, 'user')

    user_client.post('/user/dashboard', data={
        'action': 'update', 'ticket_id': ticket_id,
        'title': 'Renamed ticket', 'status': 'Closed'})
    db.session.expire_all()
    ticket = db.session.get(Ticket, ticket_id)
    assert (ticket.title, ticket.status) == ('Renamed ticket', 'Open')


def test_user_sees_status_changed_by_admin(user_client, log_in, admin_id, ticket_id):
    admin = log_in('admin', 'adminuser', 'AdminPass1!')
    assert 'name="status"' in _open(admin, 'admin')
    admin.post('/admin/dashboard', data={
        'action': 'update', 'ticket_id': ticket_id, 'status': 'In Progress'})
    assert re.search(r'Status:\s*<span[^>]*>In Progress<', _open(user_client, 'user'))


# ── User filter ────────────────────────────────────────────────────────────────

def test_filter_is_labelled_and_lists_every_category(user_client):
    page = _open(user_client, 'user')
    assert '<label for="category-filter"' in page
    select = re.search(r'<select id="category-filter".*?</select>', page, re.S).group()
    options = re.findall(r'<option value="(\d*)"[^>]*>\s*(.*?)\s*</option>', select, re.S)
    assert options == [('', 'All Categories')] + [
        (str(c.id), c.name) for c in Category.query.all()]


def test_filter_shows_only_the_users_tickets_in_that_category(user_client, tickets):
    page = _open(user_client, 'user', category=_category('Software').id)
    assert _titles(page) == {'My software ticket'}
    assert 'Private' not in page
    assert _selected_filter(page) == 'Software'
    assert USER_WARNING not in page


@pytest.mark.parametrize('query', [{}, {'category': ''}, {'category': '  '}],
                         ids=['missing', 'blank', 'spaces'])
def test_all_categories_shows_all_of_the_users_tickets(user_client, tickets, query):
    _open(user_client, 'user', category=_category('Software').id)
    page = _open(user_client, 'user', **query)
    assert _titles(page) == {'My software ticket', 'My hardware ticket'}
    assert 'Private' not in page
    assert _selected_filter(page) == 'All Categories'
    assert USER_WARNING not in page


@pytest.mark.parametrize('value', INVALID_CATEGORIES)
def test_invalid_category_shows_the_users_tickets_and_a_warning(user_client, tickets, value):
    page = _open(user_client, 'user', category=value)
    assert _titles(page) == {'My software ticket', 'My hardware ticket'}
    assert 'Private' not in page
    assert _selected_filter(page) == 'All Categories'
    assert page.count(USER_WARNING) == 1
    assert USER_WARNING not in _open(user_client, 'user')


def test_empty_messages_say_why_no_tickets_are_shown(user_client, second_user_id):
    network = _category('Network')
    _add_ticket(second_user_id, network, 'Private network ticket')
    filtered = _open(user_client, 'user', category=network.id)
    assert 'You have no tickets in the Network category.' in filtered
    assert 'You have not created any tickets yet.' not in filtered
    assert 'Private' not in filtered
    assert 'You have not created any tickets yet.' in _open(user_client, 'user')


def test_action_on_a_filtered_page_returns_to_all_categories(user_client, ticket_id):
    category_id = db.session.get(Ticket, ticket_id).category_id
    response = user_client.post(f'/user/dashboard?category={category_id}', data={
        'action': 'add_comment', 'ticket_id': ticket_id, 'content': 'A remark'})
    assert response.location == '/user/dashboard'


# ── Admin filter ───────────────────────────────────────────────────────────────

ALL_TITLES = {'My software ticket', 'My hardware ticket', 'Private software ticket'}


def test_admin_filter_still_shows_every_users_tickets(admin_client, tickets):
    page = _open(admin_client, 'admin', category=_category('Software').id)
    assert _titles(page) == {'My software ticket', 'Private software ticket'}
    assert _titles(_open(admin_client, 'admin')) == ALL_TITLES
    assert _titles(_open(admin_client, 'admin', category='')) == ALL_TITLES


@pytest.mark.parametrize('value', INVALID_CATEGORIES)
def test_invalid_admin_category_shows_all_tickets_and_a_warning(admin_client, tickets, value):
    page = _open(admin_client, 'admin', category=value)
    assert _titles(page) == ALL_TITLES
    assert page.count(ADMIN_WARNING) == 1


def test_filter_does_not_open_the_other_roles_dashboard(user_client, log_in, admin_id):
    admin = log_in('admin', 'adminuser', 'AdminPass1!')
    category_id = _category('Software').id
    assert user_client.get(f'/admin/dashboard?category={category_id}').status_code == 403
    assert admin.get(f'/user/dashboard?category={category_id}').status_code == 403
