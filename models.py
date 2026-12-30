import sqlite3

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import relationship

# hide_parameters keeps submitted values out of SQLAlchemy's error text.
# pool_pre_ping replaces a saved connection that the server has closed: hosted
# databases such as Neon drop connections when idle, and the next request would fail.
# Set here rather than in Config because a config's SQLALCHEMY_ENGINE_OPTIONS are
# merged over these.
db = SQLAlchemy(engine_options={'hide_parameters': True, 'pool_pre_ping': True})


@event.listens_for(Engine, 'connect')
def enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    """SQLite leaves foreign keys unenforced unless each connection opts in."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute('PRAGMA foreign_keys=ON')
        cursor.close()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.Text, nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'Admin' or 'User'

    tickets = relationship('Ticket', back_populates='user', lazy=True)
    comments = relationship('Comment', back_populates='user', lazy=True)


class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)

    tickets = relationship('Ticket', back_populates='category', lazy=True)


class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='Open')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    created_by = db.Column(db.String(50), default='user')

    user = relationship('User', back_populates='tickets')
    category = relationship('Category', back_populates='tickets')
    comments = relationship(
        'Comment',
        back_populates='ticket',
        lazy=True,
        cascade='all, delete-orphan'
    )


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    ticket_id = db.Column(db.Integer, db.ForeignKey('ticket.id'), nullable=False)

    user = relationship('User', back_populates='comments')
    ticket = relationship('Ticket', back_populates='comments')
