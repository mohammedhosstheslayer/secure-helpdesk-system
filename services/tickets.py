"""Ticket operations shared by the user and admin routes.

Callers must check permissions first: nothing here decides who may act.
Every function raises TicketError if the operation cannot be completed.
"""
import logging
from contextlib import contextmanager
from datetime import datetime, timezone

from flask import current_app

from forms import (DESCRIPTION_MIN, TITLE_MAX, TITLE_MIN, VALID_STATUS_VALUES,
                   find_category)
from models import Comment, Ticket, db
from utils.logging_config import describe_error


class TicketError(Exception):
    """The operation was refused; the message is safe to show to the user."""


def create_ticket(actor, title, description, category_id, status='Open'):
    ticket = Ticket(
        title=title, description=description, status=status,
        created_at=datetime.now(timezone.utc), user_id=actor.id,
        category_id=category_id, created_by=actor.role.lower(),
    )
    with _transaction(actor, 'creating ticket'):
        db.session.add(ticket)
    current_app.logger.info(
        '[TICKET] %s created ticket: ticket_id=%d %s=%s',
        actor.role, ticket.id, actor.role.lower(), actor.username)
    return ticket


def update_ticket(actor, ticket, categories, title=None, description=None,
                  category_id=None, status=''):
    """Apply the supplied fields, or none of them. Return False if none were given.

    A title or description of None was not supplied; a blank one is invalid.
    """
    changes = {}
    if category_id is not None:
        category = find_category(category_id, categories)
        if category is None:
            _reject(actor, ticket, f'Invalid category: category_id={category_id!r}',
                    'Please select a valid category.')
        changes['category_id'] = category.id
    if title is not None:
        if not TITLE_MIN <= len(title) <= TITLE_MAX:
            _reject(actor, ticket, f'Invalid title length: len={len(title)}',
                    f'Title must be between {TITLE_MIN} and {TITLE_MAX} characters.')
        changes['title'] = title
    if description is not None:
        if len(description) < DESCRIPTION_MIN:
            _reject(actor, ticket, f'Description too short: len={len(description)}',
                    f'Description must be at least {DESCRIPTION_MIN} characters.')
        changes['description'] = description
    if status:
        if status not in VALID_STATUS_VALUES:
            _reject(actor, ticket, f'Invalid status value: status={status!r}',
                    'Invalid status value.')
        changes['status'] = status
    if not changes:
        return False

    ticket_id = ticket.id
    with _transaction(actor, f'updating ticket {ticket_id}'):
        for field, value in changes.items():
            setattr(ticket, field, value)
    _log_done(logging.INFO, actor, 'updated ticket', ticket_id)
    return True


def delete_ticket(actor, ticket):
    ticket_id = ticket.id
    with _transaction(actor, f'deleting ticket {ticket_id}'):
        db.session.delete(ticket)
    _log_done(logging.WARNING, actor, 'deleted ticket', ticket_id)


def add_comment(actor, ticket, content):
    ticket_id = ticket.id
    with _transaction(actor, f'adding comment to ticket {ticket_id}'):
        db.session.add(Comment(ticket_id=ticket_id, user_id=actor.id, content=content))
    _log_done(logging.INFO, actor, 'added comment', ticket_id)


@contextmanager
def _transaction(actor, description):
    """Commit on success; roll back, log and raise TicketError on any failure."""
    role, username = actor.role.lower(), actor.username
    try:
        yield
        db.session.commit()
    except Exception as error:
        db.session.rollback()
        current_app.logger.error(
            '[DB] Error %s for %s=%s %s', description, role, username, describe_error(error))
        raise TicketError('An unexpected error occurred. Please try again.') from error


def _reject(actor, ticket, log_detail, message):
    current_app.logger.warning(
        '[VALIDATION] %s user=%s ticket=%d', log_detail, actor.username, ticket.id)
    raise TicketError(message)


def _log_done(level, actor, action, ticket_id):
    current_app.logger.log(
        level, '[TICKET] %s %s: ticket_id=%d %s=%s',
        actor.role, action, ticket_id, actor.role.lower(), actor.username)
