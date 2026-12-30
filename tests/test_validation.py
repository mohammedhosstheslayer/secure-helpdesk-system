"""Input validation tests: email, password strength, field lengths, status, category."""
import pytest

from models import db as _db, Ticket, User


# ── Registration: email ────────────────────────────────────────────────────────

def test_register_invalid_email(client):
    response = client.post('/register/user', data={
        'username': 'baduser',
        'email': 'not-an-email',
        'password': 'StrongPass1!',
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'User Register' in response.data or b'Invalid email' in response.data
    assert b'Registration successful' not in response.data


@pytest.mark.parametrize('role', ['user', 'admin'])
@pytest.mark.parametrize('length, accepted', [(120, True), (121, False)])
def test_register_email_length_limit(client, role, length, accepted):
    domain = '@' + 'b' * 60 + '.example.com'
    email = 'a' * (length - len(domain)) + domain
    assert len(email) == length
    response = client.post(f'/register/{role}', data={
        'username': 'longemail',
        'email': email,
        'password': 'StrongPass1!',
        'registration_code': 'test-admin-code',
    }, follow_redirects=True)
    assert (User.query.filter_by(email=email).count() == 1) is accepted
    assert (b'cannot be longer than 120 characters' in response.data) is not accepted


# ── Registration: password strength ───────────────────────────────────────────

def test_register_password_too_short(client):
    response = client.post('/register/user', data={
        'username': 'shortpass',
        'email': 'short@example.com',
        'password': 'Ab1!',  # Only 4 chars
    }, follow_redirects=True)
    assert b'Registration successful' not in response.data
    assert b'at least 8' in response.data


def test_register_password_no_uppercase(client):
    response = client.post('/register/user', data={
        'username': 'noupper',
        'email': 'noupper@example.com',
        'password': 'lowercase1!',
    }, follow_redirects=True)
    assert b'Registration successful' not in response.data
    assert b'uppercase' in response.data


def test_register_password_no_digit(client):
    response = client.post('/register/user', data={
        'username': 'nodigit',
        'email': 'nodigit@example.com',
        'password': 'NoDigitPass!',
    }, follow_redirects=True)
    assert b'Registration successful' not in response.data
    assert b'digit' in response.data


def test_register_password_no_special(client):
    response = client.post('/register/user', data={
        'username': 'nospecial',
        'email': 'nospecial@example.com',
        'password': 'NoSpecial123',
    }, follow_redirects=True)
    assert b'Registration successful' not in response.data
    assert b'special' in response.data


# ── Ticket creation: field lengths ────────────────────────────────────────────

def test_ticket_title_too_short(user_client, category_id):
    response = user_client.post('/user/create_ticket', data={
        'title': 'Hi',  # Only 2 chars, minimum is 3
        'description': 'A sufficiently long description for the ticket.',
        'status': 'Open',
        'category_id': category_id,
    }, follow_redirects=True)
    assert b'Ticket created successfully' not in response.data


def test_ticket_description_too_short(user_client, category_id):
    response = user_client.post('/user/create_ticket', data={
        'title': 'Valid Title',
        'description': 'Short',  # Only 5 chars, minimum is 10
        'status': 'Open',
        'category_id': category_id,
    }, follow_redirects=True)
    assert b'Ticket created successfully' not in response.data


# ── Ticket creation: lengths are measured after trimming ───────────────────────

@pytest.fixture(params=['user', 'admin'])
def create_ticket(request, category_id):
    """Submit the creation form as each role and return the response."""
    client = request.getfixturevalue(f'{request.param}_client')

    def submit(title='Valid Title', description='A valid description.',
               category_id=category_id):
        return client.post(f'/{request.param}/create_ticket', data={
            'title': title,
            'description': description,
            'status': 'Open',
            'category_id': category_id,
        }, follow_redirects=True)
    return submit


@pytest.mark.parametrize('title', ['a    ', '    ab', '     ', 'T' * 101])
def test_ticket_title_invalid_after_trimming(create_ticket, title):
    create_ticket(title=title)
    assert Ticket.query.count() == 0


@pytest.mark.parametrize('description', ['x' + ' ' * 12, ' ' * 12, '  Too short  '])
def test_ticket_description_invalid_after_trimming(create_ticket, description):
    create_ticket(description=description)
    assert Ticket.query.count() == 0


@pytest.mark.parametrize('title', ['Printer', 'Abc', 'T' * 100])
def test_ticket_text_is_stored_trimmed(create_ticket, title):
    create_ticket(title=f'  {title}  ', description='\n First line.\n  Second line. \n')
    ticket = Ticket.query.one()
    assert ticket.title == title
    assert ticket.description == 'First line.\n  Second line.'


# ── Ticket creation: category and status must be listed choices ────────────────

@pytest.mark.parametrize('category_value, message', [
    ('9999', b'Not a valid choice'),
    ('0', b'Not a valid choice'),
    ('-1', b'Not a valid choice'),
    ('abc', b'could not coerce'),
    ('', b'could not coerce'),
])
def test_create_ticket_invalid_category_rejected(create_ticket, category_value, message):
    response = create_ticket(category_id=category_value)
    assert message in response.data
    assert Ticket.query.count() == 0


@pytest.mark.parametrize('status', ['Hacked', 'open', ''])
def test_admin_create_ticket_invalid_status_rejected(admin_client, category_id, status):
    admin_client.post('/admin/create_ticket', data={
        'title': 'Valid Title',
        'description': 'A valid description.',
        'status': status,
        'category_id': category_id,
    }, follow_redirects=True)
    assert Ticket.query.count() == 0


# ── Admin: status whitelist ────────────────────────────────────────────────────

def test_admin_update_invalid_status(admin_client, ticket_id):
    response = admin_client.post('/admin/dashboard', data={
        'action': 'update',
        'ticket_id': ticket_id,
        'status': 'Hacked',  # Not in VALID_STATUS_VALUES
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'Invalid status value' in response.data


# ── Ticket update: category must exist ─────────────────────────────────────────

# The last value is larger than a 64-bit integer column can hold.
INVALID_CATEGORY_IDS = ['9999', '0', '-1', 'abc', '1.5', '', '99999999999999999999']


def _ticket_fields(ticket_id):
    """Read column values with a query, so uncommitted changes are caught too."""
    return tuple(_db.session.query(
        Ticket.title, Ticket.description, Ticket.status,
        Ticket.category_id, Ticket.user_id,
    ).filter_by(id=ticket_id).one())


def _assert_invalid_category_rejected(client, url, ticket_id, category_value):
    before = _ticket_fields(ticket_id)
    response = client.post(url, data={
        'action': 'update',
        'ticket_id': ticket_id,
        'title': 'Otherwise Valid Title',
        'description': 'An otherwise valid new description.',
        'status': 'Closed',
        'category_id': category_value,
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'Please select a valid category' in response.data
    assert b'Ticket updated successfully' not in response.data
    assert _ticket_fields(ticket_id) == before


@pytest.mark.parametrize('category_value', INVALID_CATEGORY_IDS)
def test_user_update_invalid_category_rejected(user_client, ticket_id, category_value):
    _assert_invalid_category_rejected(
        user_client, '/user/dashboard', ticket_id, category_value)


@pytest.mark.parametrize('category_value', INVALID_CATEGORY_IDS)
def test_admin_update_invalid_category_rejected(admin_client, ticket_id, category_value):
    _assert_invalid_category_rejected(
        admin_client, '/admin/dashboard', ticket_id, category_value)


def test_ownership_checked_before_category(user_client, other_ticket_id):
    response = user_client.post('/user/dashboard', data={
        'action': 'update',
        'ticket_id': other_ticket_id,
        'category_id': '9999',
    })
    assert response.status_code == 403
