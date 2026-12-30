"""Access-control tests: who can reach which routes."""
import pytest

from models import db as _db, Comment, Ticket


# ── Unauthenticated redirects ──────────────────────────────────────────────────

def test_unauthenticated_redirected_from_user_dashboard(client):
    response = client.get('/user/dashboard')
    # login_manager redirects unauthenticated requests to login_view (main.home)
    assert response.status_code == 302


def test_unauthenticated_redirected_from_admin_dashboard(client):
    response = client.get('/admin/dashboard')
    assert response.status_code == 302


def test_unauthenticated_cannot_create_ticket(client):
    response = client.get('/user/create_ticket')
    assert response.status_code == 302


# ── Role-based access ──────────────────────────────────────────────────────────

def test_user_blocked_from_admin_dashboard(user_client):
    response = user_client.get('/admin/dashboard')
    assert response.status_code == 403
    assert b'Access Denied' in response.data


def test_user_blocked_from_admin_create_ticket(user_client):
    response = user_client.get('/admin/create_ticket')
    assert response.status_code == 403


def test_admin_blocked_from_user_dashboard(admin_client):
    response = admin_client.get('/user/dashboard')
    assert response.status_code == 403
    assert b'Access Denied' in response.data


# ── Cross-user ticket access ───────────────────────────────────────────────────

def test_user_cannot_update_others_ticket(app, user_client, other_ticket_id):
    response = user_client.post('/user/dashboard', data={
        'action': 'update',
        'ticket_id': other_ticket_id,
        'title': 'Injected Title',
    }, follow_redirects=True)
    assert response.status_code == 403


def test_user_cannot_delete_others_ticket(app, user_client, other_ticket_id):
    response = user_client.post('/user/dashboard', data={
        'action': 'delete',
        'ticket_id': other_ticket_id,
    }, follow_redirects=True)
    assert response.status_code == 403
    # Confirm the ticket was not actually deleted.
    with app.app_context():
        assert Ticket.query.get(other_ticket_id) is not None


# ── Independent sessions ───────────────────────────────────────────────────────

PROTECTED_PAGES = ['/user/dashboard', '/user/create_ticket',
                   '/admin/dashboard', '/admin/create_ticket']


@pytest.fixture()
def clients(app, log_in, ticket_id, other_ticket_id, admin_id):
    """Four clients in use at once; ticket_id is owned by 'owner'."""
    return {
        'owner': log_in('user', 'testuser', 'TestPass1!'),
        'other': log_in('user', 'otheruser', 'TestPass1!'),
        'admin': log_in('admin', 'adminuser', 'AdminPass1!'),
        'anonymous': app.test_client(),
    }


def test_clients_do_not_share_a_login(clients):
    expected = {'owner': [200, 200, 403, 403], 'other': [200, 200, 403, 403],
                'admin': [403, 403, 200, 200], 'anonymous': [302, 302, 302, 302]}
    # Interleaved by page, so each request follows one from a different client.
    actual = {name: [] for name in clients}
    for page in PROTECTED_PAGES:
        for name, client in clients.items():
            actual[name].append(client.get(page).status_code)
    assert actual == expected


def test_each_user_sees_only_permitted_tickets(clients):
    pages = {name: clients[name].get(f'/{role}/dashboard').data
             for name, role in [('owner', 'user'), ('other', 'user'), ('admin', 'admin')]}
    assert b'Test Ticket' in pages['owner'] and b'Other User Ticket' not in pages['owner']
    assert b'Other User Ticket' in pages['other'] and b'Test Ticket' not in pages['other']
    assert b'Test Ticket' in pages['admin'] and b'Other User Ticket' in pages['admin']


def test_logging_out_one_client_leaves_others_logged_in(clients):
    clients['owner'].get('/logout')
    assert clients['owner'].get('/user/dashboard').status_code == 302
    assert clients['other'].get('/user/dashboard').status_code == 200
    assert clients['admin'].get('/admin/dashboard').status_code == 200


# Everyone except the owner and the admin, with the status each should receive.
@pytest.mark.parametrize('name, url, status', [
    ('other', '/user/dashboard', 403),
    ('other', '/admin/dashboard', 403),
    ('owner', '/admin/dashboard', 403),
    ('admin', '/user/dashboard', 403),
    ('anonymous', '/user/dashboard', 302),
    ('anonymous', '/admin/dashboard', 302),
])
@pytest.mark.parametrize('action', ['update', 'delete'])
def test_unauthorised_change_has_no_effect(clients, ticket_id, name, url, status, action):
    response = clients[name].post(url, data={
        'action': action, 'ticket_id': ticket_id, 'title': 'Injected Title'})
    assert response.status_code == status
    assert _db.session.get(Ticket, ticket_id).title == 'Test Ticket'


def test_user_cannot_comment_on_others_ticket(clients, ticket_id):
    response = clients['other'].post('/user/dashboard', data={
        'action': 'add_comment', 'ticket_id': ticket_id, 'content': 'Not my ticket',
    }, follow_redirects=True)
    assert b'Ticket not found or unauthorized' in response.data
    assert Comment.query.count() == 0


def test_admin_can_comment_on_any_users_ticket(clients, ticket_id, other_ticket_id):
    for target in (ticket_id, other_ticket_id):
        clients['admin'].post('/admin/dashboard', data={
            'action': 'add_comment', 'ticket_id': target, 'content': 'Admin remark'})
    assert {c.ticket_id for c in Comment.query.all()} == {ticket_id, other_ticket_id}


@pytest.mark.parametrize('name, url, status', [
    ('admin', '/user/create_ticket', 403),
    ('owner', '/admin/create_ticket', 403),
    ('anonymous', '/user/create_ticket', 302),
    ('anonymous', '/admin/create_ticket', 302),
])
def test_unauthorised_creation_has_no_effect(clients, category_id, name, url, status):
    response = clients[name].post(url, data={
        'title': 'Injected Title', 'description': 'A valid description.',
        'status': 'Open', 'category_id': category_id})
    assert response.status_code == status
    assert Ticket.query.filter_by(title='Injected Title').count() == 0
