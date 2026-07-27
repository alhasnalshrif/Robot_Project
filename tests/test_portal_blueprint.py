from pathlib import Path

from flask import Flask
from werkzeug.security import generate_password_hash

from volt.repositories.portal_repository import PortalRepository
from volt.routes.portal import create_portal_blueprint


def test_portal_blueprint_keeps_public_urls_and_login(tmp_path):
    root = Path(__file__).resolve().parents[1]
    repository = PortalRepository(str(tmp_path / 'portal.db'))
    repository.ensure_schema(generate_password_hash('admin'))
    app = Flask('portal_test', root_path=str(root / 'src' / 'volt'))
    app.secret_key = 'test-secret'
    app.register_blueprint(create_portal_blueprint(repository, root, {'.pdf'}))
    client = app.test_client()

    assert client.get('/department-portal').status_code == 200
    assert client.get('/portal-courses').status_code == 200
    response = client.post(
        '/portal-login', data={'code': 'admin', 'password': 'admin', 'role': 'admin'}, follow_redirects=False
    )
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/portal-dashboard')
    assert client.get('/portal-dashboard').status_code == 200
