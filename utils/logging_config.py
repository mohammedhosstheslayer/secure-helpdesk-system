import logging
import os
import sys
import traceback
from logging.handlers import RotatingFileHandler

from flask.logging import default_handler

CONSOLE_HANDLER = 'helpdesk.console'
FILE_HANDLER = 'helpdesk.file'


def _type_names(error):
    driver_error = getattr(error, 'orig', None)
    names = [type(e).__name__ for e in (error, driver_error) if e is not None]
    return '/'.join(names)


def _causes(error):
    """List the errors that led to this one, as Python's own traceback would."""
    chain = [error]
    while True:
        error = error.__cause__ or (
            None if error.__suppress_context__ else error.__context__)
        if error is None or any(error is known for known in chain):
            return chain[1:]
        chain.append(error)


def _location(frame, line):
    path = frame.f_code.co_filename.replace('\\', '/')
    return f"{'/'.join(path.split('/')[-2:])}:{line} in {frame.f_code.co_name}"


def describe_error(error):
    """Describe an exception on one line without its message or any source code.

    Messages can quote submitted values and source lines can contain secrets, so
    this gives only the exception types, the driver's error code, and the file,
    line and function of each call.
    """
    driver_error = getattr(error, 'orig', None)
    code = (getattr(driver_error, 'pgcode', None)
            or getattr(driver_error, 'sqlite_errorname', None)
            or 'none')
    causes = [_type_names(e) for e in _causes(error) if e is not driver_error]
    stack = [_location(*item) for item in traceback.walk_tb(error.__traceback__)]
    return (f"type={_type_names(error)} code={code} "
            f"caused_by={','.join(causes) or 'none'} stack=[{' > '.join(stack)}]")


def _without_message(value):
    return describe_error(value) if isinstance(value, BaseException) else value


class SafeFormatter(logging.Formatter):
    """Write each event on one line, without exception messages or source code.

    Control characters are escaped, so a submitted value cannot start a new entry
    or send commands to a terminal.
    """

    def __init__(self):
        super().__init__('%(asctime)s %(levelname)-8s %(message)s',
                         datefmt='%Y-%m-%d %H:%M:%S')

    def format(self, record):
        # Work on a copy: other handlers receive the same record.
        safe = logging.makeLogRecord(vars(record))
        safe.msg = _without_message(record.msg)
        if isinstance(record.args, tuple):
            safe.args = tuple(_without_message(arg) for arg in record.args)
        elif isinstance(record.args, dict):
            safe.args = {key: _without_message(arg) for key, arg in record.args.items()}

        text = safe.getMessage()
        if record.exc_info and record.exc_info[1] is not None:
            text += f' {describe_error(record.exc_info[1])}'
        safe.msg = ''.join(
            char if char.isprintable() else char.encode('unicode_escape').decode()
            for char in text)
        # The standard formatter would append these unescaped, with source code.
        safe.args = safe.exc_info = safe.exc_text = safe.stack_info = None
        return super().format(safe)


def _report_write_failure(_record):
    """Replace logging's own report, which prints the message and full traceback."""
    if logging.raiseExceptions and sys.stderr:
        try:
            sys.stderr.write('[LOG] A log entry could not be written: '
                             f'type={sys.exc_info()[0].__name__}\n')
        except (OSError, ValueError):
            pass  # The console is unavailable too, and logging must not stop the app.


def _add_handler(logger, handler, name):
    handler.name = name
    handler.setLevel(logging.INFO)
    handler.setFormatter(SafeFormatter())
    handler.handleError = _report_write_failure
    logger.addHandler(handler)


def configure_logging(application):
    """Send application events to the console and to a file in LOG_DIR.

    Every app created here shares one logger, so handlers already in place are
    reused. If LOG_DIR has changed, the file handler moves to the new folder.
    """
    logger = application.logger
    logger.setLevel(logging.INFO)
    # Handlers on the root logger would receive the original, unsafe record.
    logger.propagate = False
    # Flask's handler would print the full text of unexpected errors.
    logger.removeHandler(default_handler)

    current = {handler.name: handler for handler in logger.handlers}
    if CONSOLE_HANDLER not in current:
        _add_handler(logger, logging.StreamHandler(), CONSOLE_HANDLER)

    path = os.path.abspath(os.path.join(application.config['LOG_DIR'], 'helpdesk.log'))
    file_handler = current.get(FILE_HANDLER)
    if file_handler:
        if file_handler.baseFilename == path:
            return
        logger.removeHandler(file_handler)
        file_handler.close()

    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        file_handler = RotatingFileHandler(
            path, maxBytes=1_048_576, backupCount=5, encoding='utf-8')
    except OSError as error:
        logger.warning('[LOG] File logging is unavailable, using the console only: type=%s',
                       type(error).__name__)
    else:
        _add_handler(logger, file_handler, FILE_HANDLER)
