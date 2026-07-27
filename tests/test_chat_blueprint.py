from types import SimpleNamespace

from flask import Flask

from volt.repositories.robot_repository import RobotRepository
from volt.routes.chat import create_chat_blueprint
from volt.services.conversation_service import match_command


class SilentLogger:
    def info(self, *args):
        pass

    def exception(self, *args):
        pass

    def warning(self, *args):
        pass


def test_chat_blueprint_command_and_status_routes(tmp_path):
    repository = RobotRepository(str(tmp_path / 'robot.db'))
    repository.ensure_schema()
    app = Flask('chat_test')
    app.secret_key = 'test-secret'
    app.register_blueprint(create_chat_blueprint(
        repository, {'ar': None, 'en': None}, lambda: None, lambda *_: '', match_command,
        lambda text, language: (f'AI: {text}', None, language), lambda *_: None,
        lambda role, message, language: repository.add_chat_message('session', role, message, language),
        lambda: 'session', SimpleNamespace(configured=False, model=''), SilentLogger(),
    ))
    client = app.test_client()

    assert client.post('/save-settings', json={'question': 'Hello', 'answer': 'Hi'}).status_code == 200
    questions = client.get('/get-questions').get_json()
    assert any(question['question'] == 'hello' for question in questions)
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
    response = client.post('/trigger-local-record', json={'lang': 'en'})
    assert response.status_code == 200
    assert response.get_json()['user_said'] == 'No clear audio detected'
