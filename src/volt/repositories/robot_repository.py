"""Repository for robot locations, settings, and local voice commands."""

from __future__ import annotations

import sqlite3
from datetime import datetime


class RobotRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def ensure_schema(self) -> None:
        """Create the robot database and its lightweight migrations."""
        with self._connect() as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS windows_commands
                            (id INTEGER PRIMARY KEY AUTOINCREMENT, question TEXT UNIQUE, answer TEXT)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS robot_settings (key TEXT PRIMARY KEY, value TEXT)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS locations
                            (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, description TEXT, password TEXT)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS robot_logs
                            (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, location_id INTEGER,
                             requested_by TEXT, event TEXT, state TEXT, message TEXT, created_at TEXT)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS conversation_history
                            (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT,
                             message TEXT, language TEXT, created_at TEXT)''')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_conversation_session_time ON conversation_history(session_id, id)')
            conn.execute('''CREATE TABLE IF NOT EXISTS ai_logs
                            (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, provider TEXT, model TEXT,
                             tool_name TEXT, duration_ms INTEGER, success INTEGER, created_at TEXT)''')
            ai_log_columns = {row[1] for row in conn.execute('PRAGMA table_info(ai_logs)')}
            if 'tool_name' not in ai_log_columns:
                conn.execute('ALTER TABLE ai_logs ADD COLUMN tool_name TEXT')
            conn.execute('INSERT OR IGNORE INTO robot_settings (key, value) VALUES ("voice_speed", "150")')
            conn.execute(
                'INSERT OR IGNORE INTO windows_commands (question, answer) VALUES (?, ?)',
                ('who are you', 'I am your educational robot.'),
            )
            conn.execute(
                'INSERT OR IGNORE INTO windows_commands (question, answer) VALUES (?, ?)',
                ('من انت', 'أنا الروبوت التعليمي الخاص بك، أعمل بالكامل محلياً وبدون إنترنت.'),
            )

    def list_locations(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute('SELECT id, name, description FROM locations ORDER BY id').fetchall()
        return [{'id': row[0], 'name': row[1], 'desc': row[2]} for row in rows]

    def get_location(self, location_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute('SELECT id, name, description FROM locations WHERE id=?', (location_id,)).fetchone()
        return {'id': row[0], 'name': row[1], 'desc': row[2]} if row else None

    def create_location(self, name: str, description: str, password: str = '') -> int:
        with self._connect() as conn:
            cursor = conn.execute(
                'INSERT INTO locations (name, description, password) VALUES (?, ?, ?)',
                (name, description, password),
            )
        return cursor.lastrowid

    def update_location(self, location_id: int, name: str, description: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute('UPDATE locations SET name=?, description=? WHERE id=?', (name, description, location_id))
        return cursor.rowcount > 0

    def delete_location(self, location_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.execute('DELETE FROM locations WHERE id=?', (location_id,))
        return cursor.rowcount > 0

    def get_voice_speed(self, default: int = 150) -> int:
        with self._connect() as conn:
            row = conn.execute('SELECT value FROM robot_settings WHERE key="voice_speed"').fetchone()
        try:
            return int(row[0]) if row else default
        except (TypeError, ValueError):
            return default

    def set_voice_speed(self, speed: int) -> None:
        with self._connect() as conn:
            conn.execute('INSERT OR REPLACE INTO robot_settings (key, value) VALUES ("voice_speed", ?)', (str(speed),))

    def list_commands(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute('SELECT id, question, answer FROM windows_commands ORDER BY id').fetchall()
        return [{'id': row[0], 'question': row[1], 'answer': row[2]} for row in rows]

    def command_pairs(self) -> list[tuple[str, str]]:
        with self._connect() as conn:
            return conn.execute('SELECT question, answer FROM windows_commands').fetchall()

    def save_command(self, question: str, answer: str, command_id: int | None = None) -> None:
        with self._connect() as conn:
            if command_id:
                conn.execute('UPDATE windows_commands SET question=?, answer=? WHERE id=?', (question, answer, command_id))
            else:
                conn.execute('INSERT OR REPLACE INTO windows_commands (question, answer) VALUES (?, ?)', (question, answer))

    def delete_command(self, command_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.execute('DELETE FROM windows_commands WHERE id=?', (command_id,))
        return cursor.rowcount > 0

    def log_robot_event(self, task, event: str) -> None:
        with self._connect() as conn:
            conn.execute(
                '''INSERT INTO robot_logs (task_id, location_id, requested_by, event, state, message, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)''',
                (task.id, task.location_id, task.requested_by, event, task.state.value, task.error,
                 datetime.now().isoformat(timespec='seconds')),
            )

    def recent_robot_logs(self, limit: int = 30) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                '''SELECT task_id, location_id, requested_by, event, state, message, created_at
                   FROM robot_logs ORDER BY id DESC LIMIT ?''', (limit,)
            ).fetchall()
        return [
            {'task_id': row[0], 'location_id': row[1], 'requested_by': row[2], 'event': row[3],
             'state': row[4], 'message': row[5], 'created_at': row[6]}
            for row in rows
        ]

    def add_chat_message(self, session_id: str, role: str, message: str, language: str) -> None:
        with self._connect() as conn:
            conn.execute(
                '''INSERT INTO conversation_history (session_id, role, message, language, created_at)
                   VALUES (?, ?, ?, ?, ?)''',
                (session_id, role, message, language, datetime.now().isoformat(timespec='seconds')),
            )

    def recent_chat_messages(self, session_id: str, limit: int = 30) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                '''SELECT role, message, language, created_at FROM conversation_history
                   WHERE session_id=? ORDER BY id DESC LIMIT ?''', (session_id, limit)
            ).fetchall()
        return [
            {'role': row[0], 'message': row[1], 'language': row[2], 'created_at': row[3]}
            for row in reversed(rows)
        ]

    def recent_chat_context(self, session_id: str, limit: int = 8) -> str:
        messages = self.recent_chat_messages(session_id, limit)
        return '\n'.join(f"{message['role']}: {message['message']}" for message in messages) or '(empty)'

    def delete_chat_history(self, session_id: str) -> int:
        with self._connect() as conn:
            result = conn.execute('DELETE FROM conversation_history WHERE session_id=?', (session_id,))
        return result.rowcount

    def log_ai_call(
        self, session_id: str, provider: str, model: str, duration_ms: int, success: bool, tool_name: str | None = None
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                '''INSERT INTO ai_logs (session_id, provider, model, tool_name, duration_ms, success, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)''',
                (session_id, provider, model, tool_name, duration_ms, int(success), datetime.now().isoformat(timespec='seconds')),
            )
