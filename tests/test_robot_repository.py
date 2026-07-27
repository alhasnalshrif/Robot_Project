import sqlite3
from types import SimpleNamespace

from volt.repositories.robot_repository import RobotRepository


def build_robot_db(path):
    with sqlite3.connect(path) as conn:
        conn.executescript('''
            CREATE TABLE locations (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, description TEXT, password TEXT);
            CREATE TABLE robot_settings (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE windows_commands (id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT UNIQUE, answer TEXT);
        ''')


def test_repository_crud(tmp_path):
    db_path = tmp_path / 'robot.db'
    build_robot_db(db_path)
    repository = RobotRepository(str(db_path))

    location_id = repository.create_location('Lab 1', 'Welcome to Lab 1')
    assert repository.get_location(location_id)['name'] == 'Lab 1'
    assert repository.update_location(location_id, 'Lab One', 'Updated')
    assert repository.list_locations()[0]['desc'] == 'Updated'

    repository.set_voice_speed(175)
    assert repository.get_voice_speed() == 175

    repository.save_command('who are you', 'I am VOLT')
    command = repository.list_commands()[0]
    assert command['answer'] == 'I am VOLT'
    assert repository.delete_command(command['id'])
    assert repository.delete_location(location_id)


def test_repository_audit_and_conversation_storage(tmp_path):
    repository = RobotRepository(str(tmp_path / 'robot.db'))
    repository.ensure_schema()
    task = SimpleNamespace(
        id='task-1', location_id=4, requested_by='student-1', event='ignored',
        state=SimpleNamespace(value='arrived'), error=None,
    )
    repository.log_robot_event(task, 'arrived')
    assert repository.recent_robot_logs()[0]['task_id'] == 'task-1'

    repository.add_chat_message('session-1', 'user', 'hello', 'en')
    repository.add_chat_message('session-1', 'assistant', 'welcome', 'en')
    assert repository.recent_chat_context('session-1') == 'user: hello\nassistant: welcome'
    assert repository.recent_chat_messages('other-session') == []
    repository.log_ai_call('session-1', 'qwen', 'qwen-plus', 42, True, 'move_robot')
    assert repository.delete_chat_history('session-1') == 2
    assert repository.recent_chat_messages('session-1') == []
    with sqlite3.connect(tmp_path / 'robot.db') as conn:
        assert conn.execute('SELECT tool_name FROM ai_logs').fetchone()[0] == 'move_robot'
