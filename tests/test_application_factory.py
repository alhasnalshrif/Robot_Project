from types import SimpleNamespace

from volt.application import create_app
from volt.repositories.portal_repository import PortalRepository
from volt.repositories.robot_repository import RobotRepository


class IdleManager:
    def start_move(self, *args):
        return True, 'task-1'

    def start_return(self, *args):
        return True, 'task-2'

    def cancel(self):
        pass

    def status(self):
        return {'state': 'idle', 'is_busy': False, 'task': None, 'last_response': None}


class SimulatedTransport:
    simulate = True

    def connect(self):
        return True


class Logger:
    def warning(self, *args):
        pass

    def exception(self, *args):
        pass

    def info(self, *args):
        pass


def test_factory_works_with_injected_components_only(tmp_path):
    robot_repository = RobotRepository(str(tmp_path / 'robot.db'))
    portal_repository = PortalRepository(str(tmp_path / 'portal.db'))
    robot_repository.ensure_schema()
    portal_repository.ensure_schema('test-admin-hash')
    settings = SimpleNamespace(secret_key='test', max_upload_bytes=1024)
    app = create_app(settings, {
        'base_dir': tmp_path,
        'allowed_upload_extensions': {'.pdf'},
        'robot_repository': robot_repository,
        'portal_repository': portal_repository,
        'robot_manager': IdleManager(),
        'transport': SimulatedTransport(),
        'logger': Logger(),
        'vosk_models': {'ar': None, 'en': None},
        'record_audio': lambda: None,
        'transcribe': lambda *_: '',
        'command_matcher': lambda *_: SimpleNamespace(answer=None, suggestions=[]),
        'ask_ai': lambda text, language: (None, None, language),
        'speak': lambda *_: None,
        'log_chat': lambda *_: None,
        'current_session_id': lambda: 'factory-test',
        'qwen_client': SimpleNamespace(configured=False, model=''),
    }, {'TESTING': True})

    client = app.test_client()
    assert app.config['TESTING'] is True
    assert client.get('/').status_code == 200
    assert client.get('/api/connection-status').get_json()['connected'] is True
