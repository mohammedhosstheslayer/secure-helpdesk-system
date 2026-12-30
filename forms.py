import re
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, TextAreaField, SelectChoice, SelectField
from wtforms.validators import DataRequired, Email, Length, ValidationError

TITLE_MIN, TITLE_MAX = 3, 100
DESCRIPTION_MIN = 10

VALID_STATUSES = [SelectChoice('Open'), SelectChoice('In Progress'), SelectChoice('Closed')]
VALID_STATUS_VALUES = frozenset(c.value for c in VALID_STATUSES)


def find_category(submitted_id, categories):
    """Return the category whose ID matches the submitted text, or None."""
    submitted_id = submitted_id.strip()
    return next((c for c in categories if str(c.id) == submitted_id), None)


def strip_whitespace(value):
    """Field filter: runs before validation, so lengths ignore outer spaces."""
    return value.strip() if value else value


def strong_password(form, field):
    """Enforce complexity: upper, lower, digit, special character."""
    p = field.data or ''
    missing = []
    if not re.search(r'[A-Z]', p):
        missing.append('one uppercase letter')
    if not re.search(r'[a-z]', p):
        missing.append('one lowercase letter')
    if not re.search(r'[0-9]', p):
        missing.append('one digit (0-9)')
    if not re.search(r'[!@#$%^&*()\-_=+\[\]{};:\'",.<>?/\\|`~]', p):
        missing.append('one special character (!@#$%^ etc.)')
    if missing:
        raise ValidationError('Password must contain at least: ' + ', '.join(missing) + '.')


class AdminLoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
    password = PasswordField('Password', validators=[DataRequired()])


class UserLoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=80)])
    password = PasswordField('Password', validators=[DataRequired()])


class AdminRegisterForm(FlaskForm):
    username          = StringField('Username', filters=[strip_whitespace],
                                    validators=[DataRequired(), Length(min=3, max=80)])
    email             = StringField('Email', validators=[DataRequired(), Email(), Length(max=120)])
    password          = PasswordField('Password', validators=[
                            DataRequired(),
                            Length(min=8, message='Password must be at least 8 characters.'),
                            strong_password,
                        ])
    registration_code = StringField('Admin Registration Code', validators=[
                            DataRequired(message='Registration code is required.')
                        ])


class UserRegisterForm(FlaskForm):
    username = StringField('Username', filters=[strip_whitespace],
                           validators=[DataRequired(), Length(min=3, max=80)])
    email    = StringField('Email', validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField('Password', validators=[
                   DataRequired(),
                   Length(min=8, message='Password must be at least 8 characters.'),
                   strong_password,
               ])


class TicketForm(FlaskForm):
    title       = StringField('Title', filters=[strip_whitespace],
                              validators=[DataRequired(), Length(min=TITLE_MIN, max=TITLE_MAX)])
    description = TextAreaField('Description', filters=[strip_whitespace], validators=[
                      DataRequired(),
                      Length(min=DESCRIPTION_MIN,
                             message=f'Description must be at least {DESCRIPTION_MIN} characters.')
                  ])
    status      = SelectField('Status', choices=VALID_STATUSES, default='Open')
    # Choices populated dynamically in the route before validation.
    category_id = SelectField('Category', coerce=int)


class CommentForm(FlaskForm):
    content = TextAreaField('Comment', validators=[
                  DataRequired(),
                  Length(min=1, max=1000, message='Comment must be between 1 and 1000 characters.')
              ])
