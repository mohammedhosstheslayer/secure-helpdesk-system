"""Authentication tests: registration, login, logout."""
import pytest
from werkzeug.security import generate_password_hash

from models import db as _db, User


def _register(client, role, username, email):
    return client.post(f'/register/{role}', data={
        'username': username,
        'email': email,
        'password': 'StrongPass1!',
        'registration_code': 'test-admin-code',  # ignored by the user form
    }, follow_redirects=True)


# ── User registration ──────────────────────────────────────────────────────────

def test_user_register_success(client):
    response = client.post('/register/user', data={
        'username': 'newuser',
        'email': 'new@example.com',
        'password': 'StrongPass1!',
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'User Login' in response.data


def test_user_register_duplicate_email(client, user_id):
    response = client.post('/register/user', data={
        'username': 'differentname',
        'email': 'user@test.com',  # same email as user_id fixture
        'password': 'StrongPass1!',
    }, follow_redirects=True)
    assert b'Email already registered' in response.data


def test_user_register_duplicate_username(client, user_id):
    response = client.post('/register/user', data={
        'username': 'testuser',  # same username as user_id fixture
        'email': 'different@example.com',
        'password': 'StrongPass1!',
    }, follow_redirects=True)
    assert b'Username already taken' in response.data


# ── Registration: rules shared by both roles ───────────────────────────────────
# The existing account is always an ordinary user, so the 'admin' cases also
# prove that duplicates are detected across roles.

@pytest.mark.parametrize('role', ['user', 'admin'])
@pytest.mark.parametrize('username', ['TESTUSER', 'TestUser', '  testuser  '])
def test_register_username_differing_only_by_case_or_padding(client, user_id, role, username):
    response = _register(client, role, username, 'different@example.com')
    assert b'Username already taken' in response.data
    assert User.query.count() == 1


@pytest.mark.parametrize('role', ['user', 'admin'])
def test_register_email_differing_only_by_case(client, user_id, role):
    response = _register(client, role, 'differentname', 'USER@Test.com')
    assert b'Email already registered' in response.data
    assert User.query.count() == 1


def test_register_user_cannot_reuse_admin_details(client, admin_id):
    response = _register(client, 'user', 'AdminUser', 'different@example.com')
    assert b'Username already taken' in response.data
    response = _register(client, 'user', 'differentname', 'ADMIN@test.com')
    assert b'Email already registered' in response.data
    assert User.query.count() == 1


def test_register_exact_duplicate_of_accented_username(client):
    """SQLite's lower() leaves accented letters alone; an exact copy must still match."""
    _register(client, 'user', 'ÉMILE', 'first@example.com')
    response = _register(client, 'user', 'ÉMILE', 'second@example.com')
    assert b'Username already taken' in response.data


@pytest.mark.parametrize('role, dashboard', [
    ('user', b'User Dashboard'),
    ('admin', b'Admin Dashboard'),
])
def test_registered_username_is_trimmed_and_can_log_in(client, role, dashboard):
    _register(client, role, '  New.Person  ', 'person@example.com')
    assert User.query.one().username == 'New.Person'  # Capitalisation is kept
    response = client.post(f'/login/{role}', data={
        'username': 'New.Person',
        'password': 'StrongPass1!',
    }, follow_redirects=True)
    assert dashboard in response.data


@pytest.mark.parametrize('username', ['a  ', '  ab', '     '])
def test_register_username_too_short_after_trimming(client, username):
    _register(client, 'user', username, 'short@example.com')
    assert User.query.count() == 0


def test_register_password_is_not_trimmed(client):
    client.post('/register/user', data={
        'username': 'spacepass',
        'email': 'spacepass@example.com',
        'password': ' StrongPass1! ',
    })
    trimmed = client.post('/login/user', data={
        'username': 'spacepass', 'password': 'StrongPass1!'}, follow_redirects=True)
    assert b'Invalid user credentials' in trimmed.data
    exact = client.post('/login/user', data={
        'username': 'spacepass', 'password': ' StrongPass1! '}, follow_redirects=True)
    assert b'User Dashboard' in exact.data


@pytest.mark.parametrize('username', ['  padded  ', 'TESTUSER', 'testuser'])
def test_existing_unusual_usernames_can_still_log_in(client, username):
    """Accounts created before these rules, including a pair differing only by case."""
    _db.session.add_all([
        User(username=name, email=f'legacy{i}@example.com', role='User',
             password=generate_password_hash(f'LegacyPass{i}!'))
        for i, name in enumerate(['  padded  ', 'TESTUSER', 'testuser'])
    ])
    _db.session.commit()
    index = ['  padded  ', 'TESTUSER', 'testuser'].index(username)
    response = client.post('/login/user', data={
        'username': username,
        'password': f'LegacyPass{index}!',
    }, follow_redirects=True)
    assert b'User Dashboard' in response.data


# ── User login ─────────────────────────────────────────────────────────────────

def test_user_login_success(client, user_id):
    response = client.post('/login/user', data={
        'username': 'testuser',
        'password': 'TestPass1!',
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'User Dashboard' in response.data


def test_user_login_wrong_password(client, user_id):
    response = client.post('/login/user', data={
        'username': 'testuser',
        'password': 'WrongPassword1!',
    }, follow_redirects=True)
    assert b'Invalid user credentials' in response.data


def test_user_login_wrong_role(client, admin_id):
    # Admin account cannot log in via the user login endpoint.
    response = client.post('/login/user', data={
        'username': 'adminuser',
        'password': 'AdminPass1!',
    }, follow_redirects=True)
    assert b'Invalid user credentials' in response.data


# ── Admin registration ─────────────────────────────────────────────────────────

def test_admin_register_success(client):
    response = client.post('/register/admin', data={
        'username': 'newadmin',
        'email': 'newadmin@example.com',
        'password': 'AdminPass1!',
        'registration_code': 'test-admin-code',
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'Admin Login' in response.data


def test_admin_register_wrong_code(client):
    response = client.post('/register/admin', data={
        'username': 'newadmin',
        'email': 'newadmin@example.com',
        'password': 'AdminPass1!',
        'registration_code': 'wrong-code',
    }, follow_redirects=True)
    assert b'Invalid registration code' in response.data


# ── Admin login ────────────────────────────────────────────────────────────────

def test_admin_login_success(client, admin_id):
    response = client.post('/login/admin', data={
        'username': 'adminuser',
        'password': 'AdminPass1!',
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'Admin Dashboard' in response.data


def test_admin_login_wrong_password(client, admin_id):
    response = client.post('/login/admin', data={
        'username': 'adminuser',
        'password': 'WrongPassword1!',
    }, follow_redirects=True)
    assert b'Invalid admin credentials' in response.data


# ── Logout ─────────────────────────────────────────────────────────────────────

def test_logout(user_client):
    response = user_client.get('/logout', follow_redirects=True)
    assert response.status_code == 200
    # home.html is rendered after logout (no flash block there, but the
    # page title confirms we reached the home page).
    assert b'Support Ticket System' in response.data
    # Confirm session is cleared: protected route now redirects away.
    response2 = user_client.get('/user/dashboard', follow_redirects=True)
    assert b'User Dashboard' not in response2.data
