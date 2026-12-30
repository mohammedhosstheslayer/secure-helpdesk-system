import os


def database_url(url):
    """Select the installed PostgreSQL driver, psycopg2, unless the URL names one.

    SQLAlchemy 2.1 would otherwise look for psycopg, and it rejects the older
    postgres:// form that some hosts supply.
    """
    scheme, separator, rest = url.partition('://')
    if scheme in ('postgres', 'postgresql'):
        scheme = 'postgresql+psycopg2'
    return scheme + separator + rest


class Config:
    # Set these in .env locally (see .env.example); never rely on the defaults in production.
    SECRET_KEY = os.environ.get('SECRET_KEY', 'change-me-before-deploying')
    SQLALCHEMY_DATABASE_URI = database_url(
        os.environ.get('DATABASE_URL', 'sqlite:///support.db'))
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Folder for helpdesk.log. Events always go to the console as well.
    LOG_DIR = os.environ.get('LOG_DIR') or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 'logs')

    # Session hardening
    SESSION_COOKIE_HTTPONLY = True          # JS cannot read the session cookie
    SESSION_COOKIE_SAMESITE = 'Lax'        # CSRF mitigation for cross-site requests
    # Set SESSION_COOKIE_SECURE=true in production (HTTPS only)
    SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'false').lower() == 'true'

    # Admin self-registration gate. If empty, /register/admin is completely disabled.
    ADMIN_REGISTRATION_CODE = os.environ.get('ADMIN_REGISTRATION_CODE', '')
