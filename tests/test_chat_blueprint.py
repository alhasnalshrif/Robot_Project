from types import SimpleNamespace
from io import BytesIO

from flask import Flask

from volt.repositories.robot_repository import RobotRepository
from volt.routes.chat import create_chat_blueprint
from volt.core.events import EventBus
from volt.core.metrics import PerformanceMetrics
from volt.ai.tool_registry import Tool, ToolRegistry
from volt.ai.planner import ToolPlanner
from volt.services.intent_service import IntentEngine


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
    metrics = PerformanceMetrics()
    events = EventBus()
    app.register_blueprint(create_chat_blueprint(
        repository, None, lambda: None, lambda *_: '',
        lambda text, language: (f'AI: {text}', None, language), lambda *_: None,
        lambda role, message, language: repository.add_chat_message('session', role, message, language),
        lambda: 'session', SimpleNamespace(configured=False, model=''), SilentLogger(),
        event_bus=events, performance_metrics=metrics,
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
    debug = client.get('/api/debug/ai').get_json()
    assert {'timeline', 'action_history', 'metrics', 'events'} <= debug.keys()
    benchmark = client.get('/api/benchmark/report').get_json()
    assert benchmark['measurements']['response_total']['samples'] == 2
    response = client.post('/trigger-local-record', json={'lang': 'en'})
    assert response.status_code == 200
    assert response.get_json()['user_said'] == 'No clear audio detected'


def test_chat_debug_tracks_planned_tool_action_and_timeline(tmp_path):
    repository = RobotRepository(str(tmp_path / 'robot.db'))
    repository.ensure_schema()
    location_id = repository.create_location('Lab 4', 'Lab 4')
    registry = ToolRegistry()
    registry.register(Tool('move_robot', 'Move', {'location_id': 'integer'}, lambda args: {'ok': True, 'message': 'Moving'}))
    app = Flask('chat-planner-test')
    app.secret_key = 'test-secret'
    metrics = PerformanceMetrics()
    app.register_blueprint(create_chat_blueprint(
        repository, None, lambda: None, lambda *_: '', lambda *_: (None, None, 'en'), lambda *_: None,
        lambda *args: None, lambda: 'session', SimpleNamespace(configured=False, model=''), SilentLogger(),
        tool_registry=registry, planner=ToolPlanner(IntentEngine()), event_bus=EventBus(), performance_metrics=metrics,
    ))
    client = app.test_client()
    response = client.post('/api/chat', json={'text': 'go to Lab 4'})
    assert response.get_json()['robot_answered'] == 'Moving'
    debug = client.get('/api/debug/ai').get_json()
    assert debug['action_history'][0]['tool'] == 'move_robot'
    assert any(item['stage'] == 'tool' for item in debug['timeline'])
    assert location_id == 1


def test_browser_voice_upload_does_not_require_server_microphone(tmp_path):
    repository = RobotRepository(str(tmp_path / 'robot.db'))
    repository.ensure_schema()
    app = Flask('browser-voice-test')
    app.secret_key = 'test-secret'
    app.register_blueprint(create_chat_blueprint(
        repository, None, lambda: (_ for _ in ()).throw(AssertionError('server microphone should not be used')),
        lambda _recognizer, _path: 'hello from browser', lambda text, language: (f'AI: {text}', None, language),
        lambda *_: None, lambda *args: None, lambda: 'session', SimpleNamespace(configured=False, model=''), SilentLogger(),
    ))
    response = app.test_client().post('/api/voice', data={'audio': (BytesIO(b'webm-placeholder'), 'voice.webm')})
    assert response.status_code == 200
    assert response.get_json()['user_said'] == 'hello from browser'
