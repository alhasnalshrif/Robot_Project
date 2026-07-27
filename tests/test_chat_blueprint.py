from types import SimpleNamespace

from flask import Flask

from volt.repositories.robot_repository import RobotRepository
from volt.routes.chat import create_chat_blueprint


class SilentLogger:
    def info(self, *args):
        pass

    def exception(self, *args):
        pass

    def warning(self, *args):
        pass


def test_chat_blueprint_status_routes(tmp_path):
    repository = RobotRepository(str(tmp_path / 'robot.db'))
    repository.ensure_schema()
    app = Flask('chat_test')
    app.secret_key = 'test-secret'
    app.register_blueprint(create_chat_blueprint(
        repository, None, lambda: None, lambda *_: '',
        lambda text, language: (f'AI: {text}', None, language), lambda *_: None,
        lambda role, message, language: repository.add_chat_message('session', role, message, language),
        lambda: 'session', SimpleNamespace(configured=False, model=''), SilentLogger(),
    ))
    client = app.test_client()

    text_response = client.post('/api/chat', json={'text': 'hello', 'lang': 'en'})
    assert text_response.status_code == 200
    assert text_response.get_json()['robot_answered'] == 'AI: hello'
    arabic_response = client.post('/api/chat', json={'text': 'مرحبا'})
    assert arabic_response.get_json()['lang'] == 'ar'
    assert client.post('/api/chat', json={'text': '', 'lang': 'en'}).status_code == 400
    repository.add_chat_message('session', 'user', 'hello', 'en')
    assert client.get('/api/chat-history').get_json()[0]['message'] == 'hello'
    assert client.delete('/api/chat-history').get_json()['deleted'] == 5
    assert client.get('/api/chat-history').get_json() == []
    assert client.get('/api/ai-status').get_json() == {'enabled': False, 'model': None}
    assert client.get('/api/dashboard/status').status_code == 200
    response = client.post('/trigger-local-record', json={'lang': 'en'})
    assert response.status_code == 200
    assert response.get_json()['user_said'] == 'No clear audio detected'
