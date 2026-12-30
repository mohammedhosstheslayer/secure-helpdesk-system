import logging
import os
import traceback
from logging.handlers import RotatingFileHandler


def describe_error(error):
    """Describe an exception for the log without including its message.

    Database drivers can quote submitted values in their messages, so this gives
    only the exception types, the driver's error code and the call stack.
    """
    names = [type(error).__name__]
    driver_error = getattr(error, 'orig', None)
    if driver_error is not None:
        names.append(type(driver_error).__name__)
    code = (getattr(driver_error, 'pgcode', None)
            or getattr(driver_error, 'sqlite_errorname', None)
            or 'none')
    stack = ''.join(traceback.format_tb(error.__traceback__))
    return f"type={'/'.join(names)} code={code}\n{stack}"


def configure_logging(application):
    log_dir = os.path.normpath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'logs')
    )
    os.makedirs(log_dir, exist_ok=True)

    fmt = logging.Formatter(
        '%(asctime)s %(levelname)-8s %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    file_handler = RotatingFileHandler(
        os.path.join(log_dir, 'helpdesk.log'),
        maxBytes=1_048_576,
        backupCount=5
    )
    file_handler.setFormatter(fmt)
    file_handler.setLevel(logging.INFO)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    console_handler.setLevel(logging.INFO)

    application.logger.setLevel(logging.INFO)
    application.logger.addHandler(file_handler)
    application.logger.addHandler(console_handler)
