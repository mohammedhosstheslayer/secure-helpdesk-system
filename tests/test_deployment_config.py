"""Check render.yaml and the deployment files.

render.yaml is read as text, so that no YAML package is needed just for tests.
"""
import re
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent
CONNECTION = re.compile(r'postgres(?:ql)?(?:\+\w+)?://[^\s:/@]+:([^\s@]+)@([^\s/:]+)', re.I)


def _read(name):
    return (PROJECT / name).read_text(encoding='utf-8')


def _settings():
    """The lines of render.yaml, without comments or blank lines."""
    lines = (line.split(' #')[0].rstrip() for line in _read('render.yaml').splitlines())
    return [line for line in lines if line and not line.lstrip().startswith('#')]


def _variables():
    """Map each environment variable to the setting on the line below its key."""
    lines = [line.strip() for line in _settings()]
    return {line.removeprefix('- key: '): following
            for line, following in zip(lines, lines[1:]) if line.startswith('- key: ')}


def test_only_a_free_web_service_is_created():
    lines = _settings()
    assert [line for line in lines if not line.startswith(' ')] == ['services:']
    assert [line.strip() for line in lines if line.startswith('  - ')] == ['- type: web']
    assert [line.strip() for line in lines if 'plan:' in line] == ['plan: free']
    assert not any('fromDatabase' in line for line in lines)


def test_web_service_is_in_frankfurt():
    """The nearest Render region to the Neon database in London."""
    assert [line.strip() for line in _settings() if 'region:' in line] == ['region: frankfurt']


def test_database_is_set_up_before_gunicorn_starts():
    assert '    startCommand: flask setup-db && gunicorn app:app' in _settings()


def test_secrets_are_not_stored_in_the_blueprint():
    assert _variables() == {
        'FLASK_APP': 'value: app',
        'SECRET_KEY': 'generateValue: true',
        'ADMIN_REGISTRATION_CODE': 'sync: false',
        'SESSION_COOKIE_SECURE': 'value: "true"',
        'FLASK_DEBUG': 'value: "0"',
        'DATABASE_URL': 'sync: false',
    }


@pytest.mark.parametrize('name', [
    'render.yaml', 'Dockerfile', 'README.md', 'RENDER_DEPLOYMENT.md', '.env.example', 'config.py'])
def test_no_real_database_address_is_committed(name):
    content = _read(name)
    placeholders = {('password', 'host'), ('PASSWORD', 'HOST')}
    assert set(CONNECTION.findall(content)) <= placeholders
    # Neon's own host names and the start of its generated passwords.
    assert not re.search(r'[\w-]+\.neon\.tech|npg_\w+', content)
