from flask import Flask

from volt.repositories.robot_repository import RobotRepository
from volt.routes.robot import create_robot_blueprint


class FakeManager:
    def __init__(self):
        self.cancelled = False

    def start_move(self, location_id, description, requested_by=None):
        return True, f'move-{location_id}'

    def start_return(self, requested_by=None):
        return True, 'return-1'

    def cancel(self):
        self.cancelled = True

    def status(self):
        return {'state': 'idle', 'is_busy': False, 'task': None, 'last_response': None}


class FakeTransport:
    simulate = True

    def connect(self):
        return True


class FakeLogger:
    def warning(self, *args):
        pass

    def exception(self, *args):
        pass


def test_robot_blueprint_preserves_local_api_contract(tmp_path):
    repository = RobotRepository(str(tmp_path / 'robot.db'))
    repository.ensure_schema()
    app = Flask('robot_test')
    app.secret_key = 'test-secret'
    manager = FakeManager()
    app.register_blueprint(create_robot_blueprint(repository, manager, FakeTransport(), FakeLogger()))
    client = app.test_client()

    created = client.post('/add-location', json={'name': 'Lab', 'desc': 'Welcome'})
    location_id = created.get_json()['id']
    assert created.status_code == 200
    assert client.post(f'/go-to-location/{location_id}').status_code == 202
    assert client.post('/api/execute-robot-tool', json={'tool': 'unknown', 'arguments': {}}).status_code == 400
    assert client.get('/api/connection-status').get_json()['connected'] is True
    assert client.get('/api/robot/status').get_json()['state'] == 'idle'
