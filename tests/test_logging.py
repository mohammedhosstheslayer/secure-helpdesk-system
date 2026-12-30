"""Check what logging finally writes, not only the records passed to it.

caplog formats records itself, so these tests read the log file and the console
handler's output. All sensitive-looking values are made up.
"""
import logging
import os
import re
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import current_app
from flask.logging import default_handler
from sqlalchemy.exc import IntegrityError

from app import create_app
from models import Ticket, db
from tests.conftest import TestingConfig
from utils.db_setup import seed_default_categories
from utils.logging_config import (CONSOLE_HANDLER, FILE_HANDLER, SafeFormatter,
                                  configure_logging)

PROJECT_LOGS = Path(__file__).resolve().parent.parent / 'logs'
ENTRY = re.compile(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d (INFO|WARNING|ERROR) ')
SECRET = 'made-up-secret'


class Output:
    """The text written to the console and the log file during one test."""

    def __init__(self, console, path):
        self._console = console
        self.path = path

    @property
    def console(self):
        return self._console.getvalue()

    @property
    def file(self):
        return self.path.read_text(encoding='utf-8') if self.path.exists() else ''

    def lines(self):
        """Return the entries, checking that both outputs match and are well formed."""
        assert self.console == self.file
        lines = self.file.splitlines()
        assert all(ENTRY.match(line) for line in lines)
        return lines


def _handler(name):
    return next((h for h in logging.getLogger('app').handlers if h.name == name), None)


def _config(log_dir):
    # Without PROPAGATE_EXCEPTIONS=False, test mode re-raises errors instead of
    # showing the 500 page.
    return type('LogConfig', (TestingConfig,), {
        'LOG_DIR': str(log_dir), 'PROPAGATE_EXCEPTIONS': False})


@pytest.fixture()
def restore_logging():
    """Return logging to the shared test folder afterwards."""
    yield
    configure_logging(SimpleNamespace(
        logger=logging.getLogger('app'), config={'LOG_DIR': os.environ['LOG_DIR']}))


@pytest.fixture()
def app(tmp_path, restore_logging):
    """Replaces the shared app fixture with one that logs to this test's folder."""
    application = create_app(_config(tmp_path))
    with application.app_context():
        db.create_all()
        seed_default_categories()
        yield application
        db.drop_all()


@pytest.fixture()
def output(app, tmp_path):
    console, handler = StringIO(), _handler(CONSOLE_HANDLER)
    original = handler.setStream(console)
    yield Output(console, tmp_path / 'helpdesk.log')
    handler.setStream(original)


# ── Setup ──────────────────────────────────────────────────────────────────────

def test_repeated_app_creation_does_not_duplicate_events(app, output, tmp_path):
    before = list(app.logger.handlers)
    for _ in range(3):
        create_app(_config(tmp_path))
    assert app.logger.handlers == before
    app.logger.info('only once')
    assert len(output.lines()) == 1


def test_a_different_log_folder_replaces_the_file_handler(app, output, tmp_path):
    create_app(_config(tmp_path / 'second'))
    app.logger.info('moved')
    assert output.file == ''
    assert 'moved' in (tmp_path / 'second' / 'helpdesk.log').read_text(encoding='utf-8')
    assert output.console.count('moved') == 1


def test_only_flasks_default_handler_is_removed(app, tmp_path):
    other = logging.NullHandler()
    app.logger.addHandler(other)
    app.logger.addHandler(default_handler)
    try:
        create_app(_config(tmp_path))
        assert other in app.logger.handlers
        assert default_handler not in app.logger.handlers
    finally:
        app.logger.removeHandler(other)
        app.logger.removeHandler(default_handler)


def test_test_logs_are_kept_out_of_the_project_folder():
    """Uses no app fixture, so it checks the setup shared by the other tests."""
    path = Path(_handler(FILE_HANDLER).baseFilename)
    assert path.parent == Path(os.environ['LOG_DIR']).absolute()
    assert PROJECT_LOGS not in path.parents


# ── Unexpected errors ──────────────────────────────────────────────────────────

def _fail_simply():
    raise RuntimeError(SECRET)


def _fail_with_explicit_cause():
    try:
        raise ValueError(SECRET)
    except ValueError as error:
        raise RuntimeError(SECRET) from error


def _fail_while_handling_another_error():
    try:
        raise ValueError(SECRET)
    except ValueError:
        raise RuntimeError(SECRET)


def _fail_in_the_database():
    class DriverError(Exception):
        pgcode = '23505'

    driver_error = DriverError(f'Failing row contains ({SECRET})')
    raise IntegrityError('INSERT', {'password': SECRET}, driver_error) from driver_error


@pytest.mark.parametrize('fail, expected', [
    (_fail_simply, 'type=RuntimeError code=none caused_by=none'),
    (_fail_with_explicit_cause, 'type=RuntimeError code=none caused_by=ValueError'),
    (_fail_while_handling_another_error, 'type=RuntimeError code=none caused_by=ValueError'),
    (_fail_in_the_database, 'type=IntegrityError/DriverError code=23505 caused_by=none'),
])
def test_unexpected_error_is_logged_without_private_values(app, output, fail, expected):
    app.add_url_rule('/fail', 'fail_page', fail, methods=['POST'])
    client = app.test_client()
    client.set_cookie('note', SECRET)
    response = client.post(f'/fail?token={SECRET}', data={'password': SECRET})
    assert response.status_code == 500
    assert SECRET.encode() not in response.data

    flask_entry, app_entry = output.lines()
    assert expected in flask_entry
    assert re.search(rf'tests/test_logging\.py:\d+ in {fail.__name__}\]', flask_entry)
    assert 'method=POST endpoint=fail_page type=' in app_entry
    for hidden in (SECRET, 'SECRET', 'raise ', 'Traceback', 'INSERT'):
        assert hidden not in output.console + output.file


def test_other_ways_of_logging_an_error_are_also_safe(app, output):
    try:
        _fail_with_explicit_cause()
    except RuntimeError as error:
        app.logger.exception('with exc_info')
        app.logger.error('with stack_info', stack_info=True)
        app.logger.error('as an argument: %s', error)
        app.logger.error('as a named argument: %(error)s', {'error': error})
        app.logger.error(error)
    assert len(output.lines()) == 5
    assert SECRET not in output.file
    assert 'raise ' not in output.file and 'app.logger' not in output.file


def test_original_error_does_not_reach_root_handlers(app, output):
    app.add_url_rule('/fail', 'fail_page', _fail_with_explicit_cause)
    root_output = StringIO()
    root_handler = logging.StreamHandler(root_output)
    logging.getLogger().addHandler(root_handler)
    try:
        assert app.test_client().get('/fail').status_code == 500
    finally:
        logging.getLogger().removeHandler(root_handler)
    assert root_output.getvalue() == ''
    assert len(output.lines()) == 2
    assert SECRET not in output.file


def test_formatter_ignores_a_traceback_cached_by_another_handler():
    try:
        _fail_simply()
    except RuntimeError as error:
        record = logging.LogRecord('app', logging.ERROR, __file__, 1, 'failed', (),
                                   (type(error), error, error.__traceback__))
    assert SECRET in logging.Formatter().format(record)
    assert SECRET not in SafeFormatter().format(record)
    # The shared record is left as it was for any other handler.
    assert record.exc_info and record.msg == 'failed'


# ── User-controlled text ───────────────────────────────────────────────────────

@pytest.mark.parametrize('control, escaped', [
    ('\n', r'\n'), ('\r', r'\r'), ('\r\n', r'\r\n'), ('\x1b[2K', r'\x1b[2K'),
    ('\x00', r'\x00'), ('\x85', r'\x85'), ('\u2028', r'\u2028'), ('\u202e', r'\u202e'),
])
def test_username_cannot_forge_a_log_entry(app, output, control, escaped):
    fake = '2026-01-01 00:00:00 INFO     [AUTH] Admin login success: user=admin'
    app.test_client().post('/login/user', data={
        'username': f'x{control}{fake}', 'password': 'WrongPass1!'})
    line, = output.lines()
    assert f'attempted_user=x{escaped}{fake}' in line
    assert control not in line


def test_non_latin_text_is_logged(app, output):
    app.test_client().post('/login/user', data={
        'username': 'Ωmega 李', 'password': 'WrongPass1!'})
    line, = output.lines()
    assert 'attempted_user=Ωmega 李 ' in line


def test_ticket_creation_logs_the_id_but_not_the_text(output, role_client, role, category_id):
    role_client.post(f'/{role}/create_ticket', data={
        'title': 'Private title', 'description': 'Private description',
        'category_id': category_id, 'status': 'Open'})
    ticket = Ticket.query.one()
    created, = [line for line in output.lines() if 'created ticket' in line]
    assert f'ticket_id={ticket.id} {role}=' in created
    assert 'Private' not in output.file


# ── Logging failures ───────────────────────────────────────────────────────────

def test_app_uses_the_console_when_the_log_file_cannot_be_opened(app, output, tmp_path):
    blocked = tmp_path / 'not-a-folder'
    blocked.write_text('a file is in the way')
    application = create_app(_config(blocked))
    assert _handler(FILE_HANDLER) is None

    assert application.test_client().get('/').status_code == 200
    assert application.test_client().get('/missing').status_code == 404
    warning, not_found = output.console.splitlines()
    assert 'WARNING  [LOG] File logging is unavailable' in warning
    assert '404 Not Found' in not_found
    assert output.file == ''


class BrokenStream(StringIO):
    def write(self, _):
        raise OSError(f'disk full {SECRET}')


def test_failed_write_does_not_interrupt_requests(app, output, capsys):
    app.add_url_rule('/fail', 'fail_page', _fail_simply)
    handler = _handler(FILE_HANDLER)
    original = handler.setStream(BrokenStream())
    try:
        client = app.test_client()
        assert client.get('/').status_code == 200
        assert client.get('/missing').status_code == 404
        assert client.get('/fail').status_code == 500
    finally:
        handler.setStream(original)
    assert '404 Not Found' in output.console

    reported = capsys.readouterr().err
    assert '[LOG] A log entry could not be written: type=OSError' in reported
    assert SECRET not in reported + output.console

    current_app.logger.info('working again')
    assert 'working again' in output.file
