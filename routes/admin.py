from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from wtforms import SelectChoice
from models import Category, Ticket, User
from forms import CommentForm, TicketForm, find_category, strip_whitespace
from services import tickets as ticket_service
from services.tickets import TicketError
from utils.security import admin_required

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/admin/dashboard', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_dashboard():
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
    if selected_category:
        tickets = Ticket.query.filter_by(category_id=selected_category.id).all()
    else:
        tickets = Ticket.query.all()
        if submitted_category:
            flash('That category was not found. Showing all tickets.', 'warning')

    tickets_with_user = []
    for t in tickets:
        user = User.query.get(t.user_id) if t.user_id else None
        category = Category.query.get(t.category_id)
        tickets_with_user.append((
            t,
            user.username if user else 'Unassigned',
            category.name if category else 'Unknown'
        ))

    return render_template(
        'admin_dashboard.html',
        tickets=tickets_with_user,
        categories=categories,
        selected_category=selected_category,
        comment_form=CommentForm()
    )


def _back_to_dashboard():
    return redirect(url_for('admin.admin_dashboard'))


def _update_ticket(categories):
    ticket = Ticket.query.get_or_404(request.form.get('ticket_id', type=int))
    updated = ticket_service.update_ticket(
        current_user, ticket, categories,
        title=strip_whitespace(request.form.get('title')),
        description=strip_whitespace(request.form.get('description')),
        category_id=request.form.get('category_id'),
        status=(request.form.get('status') or '').strip(),
    )
    if updated:
        flash('Ticket updated successfully.', 'success')
    else:
        flash('No fields were provided to update.', 'warning')
    return _back_to_dashboard()


def _delete_ticket():
    ticket = Ticket.query.get_or_404(request.form.get('ticket_id', type=int))
    ticket_service.delete_ticket(current_user, ticket)
    flash('Ticket deleted successfully.', 'success')
    return _back_to_dashboard()


def _add_comment():
    ticket_id = request.form.get('ticket_id', type=int)
    if ticket_id is None:
        raise TicketError('Ticket ID is missing.')

    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        raise TicketError('Ticket not found.')

    comment_form = CommentForm()
    if not comment_form.validate():
        current_app.logger.warning(
            '[VALIDATION] Invalid comment: user=%s ticket=%d', current_user.username, ticket_id)
        raise TicketError('Comment must be between 1 and 1000 characters.')
    ticket_service.add_comment(current_user, ticket, comment_form.content.data)
    flash('Comment added successfully.', 'success')
    return _back_to_dashboard()


@admin_bp.route('/admin/create_ticket', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_create_ticket():
    categories = Category.query.all()
    form = TicketForm()
    form.category_id.choices = [SelectChoice(c.id, c.name) for c in categories]

    if form.validate_on_submit():
        try:
            ticket_service.create_ticket(
                current_user, form.title.data, form.description.data,
                form.category_id.data, status=form.status.data)
            flash('Admin ticket created successfully.', 'success')
            return _back_to_dashboard()
        except TicketError as error:
            flash(str(error), 'danger')

    return render_template('admin_create_ticket.html', form=form, categories=categories)
