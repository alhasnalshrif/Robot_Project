from io import BytesIO

from flask import Flask, session

from volt.core.events import EventBus
from volt.knowledge.store import KnowledgeStore
from volt.routes.knowledge import create_knowledge_blueprint


def test_knowledge_api_requires_admin_and_imports_searchable_document(tmp_path):
    store = KnowledgeStore(str(tmp_path / 'knowledge.db'))
    store.ensure_schema()
    app = Flask('knowledge-test')
    app.secret_key = 'test'
    app.register_blueprint(create_knowledge_blueprint(store, tmp_path / 'uploads', EventBus()))
    client = app.test_client()

    assert client.get('/api/knowledge/documents').status_code == 403
    with client.session_transaction() as client_session:
        client_session['user_role'] = 'admin'
    response = client.post('/api/knowledge/import', data={'file': (BytesIO(b'Robotics laboratory is Lab 4.'), 'guide.txt')})
    assert response.status_code == 201
    assert client.get('/api/knowledge/documents').get_json()[0]['filename'] == 'guide.txt'
    assert client.get('/api/knowledge/search?q=robotics').get_json()[0]['source'] == 'guide.txt'


def test_knowledge_api_rejects_unsupported_document(tmp_path):
    store = KnowledgeStore(str(tmp_path / 'knowledge.db'))
    store.ensure_schema()
    app = Flask('knowledge-invalid-test')
    app.secret_key = 'test'
    app.register_blueprint(create_knowledge_blueprint(store, tmp_path / 'uploads', EventBus()))
    client = app.test_client()
    with client.session_transaction() as client_session:
        client_session['user_role'] = 'admin'
    response = client.post('/api/knowledge/import', data={'file': (BytesIO(b'x'), 'bad.exe')})
    assert response.status_code == 400
