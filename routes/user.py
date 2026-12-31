from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from wtforms import SelectChoice
from models import Category, Ticket
from forms import CommentForm, TicketForm, find_category, strip_whitespace
from services import tickets as ticket_service
from services.tickets import TicketError
from utils.security import user_required

user_bp = Blueprint('user', __name__)


@user_bp.route('/user/dashboard', methods=['GET', 'POST'])
@login_required
@user_required
def user_dashboard():
    categories = Category.query.all()

    if request.method == 'POST':
        action = request.form.get('action')
        try:
            if action == 'update':
                return _update_ticket(categories)
            if action == 'delete':
                return _delete_ticket()
            if action == 'add_comment':
                return _add_comment()
        except TicketError as error:
            flash(str(error), 'danger')
            return _back_to_dashboard()

    submitted_category = request.args.get('category', '').strip()
    selected_category = find_category(submitted_category, categories)
    tickets = Ticket.query.filter_by(user_id=current_user.id)
    if selected_category:
        tickets = tickets.filter_by(category_id=selected_category.id)
    elif submitted_category:
        flash('That category was not found. Showing all your tickets.', 'warning')

    return render_template(
        'user_dashboard.html',
        tickets=tickets.all(),
        categories=categories,
        selected_category=selected_category,
        comment_form=CommentForm()
    )


def _back_to_dashboard():
    return redirect(url_for('user.user_dashboard'))


def _get_own_ticket(action):
    """Return the submitted ticket, or abort if it is missing or not the user's."""
    ticket = Ticket.query.get_or_404(request.form.get('ticket_id', type=int))
    if ticket.user_id != current_user.id:
        current_app.logger.warning(
            "[SECURITY] User attempted to %s another user's ticket: "
            'user=%s ticket_id=%d owner_id=%d ip=%s',
            action, current_user.username, ticket.id, ticket.user_id, request.remote_addr)
        abort(403)
    return ticket


def _update_ticket(categories):
    ticket = _get_own_ticket('update')
    updated = ticket_service.update_ticket(
        current_user, ticket, categories,
        title=strip_whitespace(request.form.get('title')),
        description=strip_whitespace(request.form.get('description')),
        category_id=request.form.get('category_id'),
        # Status is admin-controlled, so it is never passed on.
    )
    if updated:
        flash('Ticket updated successfully.', 'success')
    else:
        flash('No fields were provided to update.', 'warning')
    return _back_to_dashboard()


def _delete_ticket():
    ticket_service.delete_ticket(current_user, _get_own_ticket('delete'))
    flash('Ticket deleted successfully.', 'success')
    return _back_to_dashboard()


def _add_comment():
    ticket_id = request.form.get('ticket_id', type=int)
    if ticket_id is None:
        raise TicketError('Ticket ID is missing.')

    ticket = Ticket.query.get(ticket_id)
    if not ticket or ticket.user_id != current_user.id:
        current_app.logger.warning(
            '[SECURITY] User attempted to comment on unauthorized ticket: '
            'user=%s ticket_id=%s ip=%s',
            current_user.username, ticket_id, request.remote_addr)
        raise TicketError('Ticket not found or unauthorized.')

    comment_form = CommentForm()
    if not comment_form.validate():
        current_app.logger.warning(
            '[VALIDATION] Invalid comment: user=%s ticket=%d', current_user.username, ticket_id)
        raise TicketError('Comment must be between 1 and 1000 characters.')
    ticket_service.add_comment(current_user, ticket, comment_form.content.data)
    flash('Comment added successfully.', 'success')
    return _back_to_dashboard()


@user_bp.route('/user/create_ticket', methods=['GET', 'POST'])
@login_required
@user_required
def user_create_ticket():
    categories = Category.query.all()
    form = TicketForm()
    # Status is admin-controlled: drop the field so any submitted value is ignored.
    del form.status
    form.category_id.choices = [SelectChoice(c.id, c.name) for c in categories]

    if form.validate_on_submit():
        try:
            ticket_service.create_ticket(
                current_user, form.title.data, form.description.data,
                form.category_id.data)
            flash('Ticket created successfully.', 'success')
            return _back_to_dashboard()
        except TicketError as error:
            flash(str(error), 'danger')

    return render_template('user_create_ticket.html', form=form, categories=categories)
