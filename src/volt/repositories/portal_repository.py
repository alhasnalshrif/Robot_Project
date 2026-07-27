"""SQLite access layer for the department portal.

Routes should deal with HTTP and templates only; all portal persistence lives
here so the same behaviour can be tested without starting Flask.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime


class PortalRepository:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def ensure_schema(self, initial_admin_password_hash: str) -> None:
        """Create and migrate the portal database independently from Flask routes."""
        with self._connect() as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS users
                (code TEXT PRIMARY KEY, password TEXT, name TEXT, role TEXT,
                 department TEXT, year TEXT, attendance INTEGER, grades TEXT,
                 title TEXT, cv TEXT, schedules TEXT)''')
            conn.execute('''CREATE TABLE IF NOT EXISTS announcements
                (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT,
                 created_by_code TEXT, created_by_name TEXT, expiry_datetime TEXT)''')
            existing_columns = {row[1] for row in conn.execute('PRAGMA table_info(announcements)')}
            for column in ('created_by_code', 'created_by_name', 'expiry_datetime'):
                if column not in existing_columns:
                    conn.execute(f'ALTER TABLE announcements ADD COLUMN {column} TEXT')
            conn.execute('''CREATE TABLE IF NOT EXISTS courses_materials
                (id INTEGER PRIMARY KEY AUTOINCREMENT, year TEXT, title TEXT,
                 material_type TEXT, path_or_link TEXT)''')
            conn.execute(
                'INSERT OR IGNORE INTO users (code, password, name, role) VALUES (?, ?, ?, ?)',
                ('admin', initial_admin_password_hash, 'مدير النظام العام', 'admin'),
            )

    def active_announcements(self) -> list[dict]:
        now = datetime.now().strftime('%Y-%m-%dT%H:%M')
        with self._connect() as conn:
            rows = conn.execute(
                '''SELECT id, content, created_by_name, expiry_datetime FROM announcements
                   WHERE expiry_datetime IS NULL OR expiry_datetime='' OR expiry_datetime>?
                   ORDER BY id DESC''',
                (now,),
            ).fetchall()
        return [{'id': row[0], 'content': row[1], 'author': row[2] or 'إدارة القسم', 'expiry': row[3]} for row in rows]

    def materials_by_year(self) -> dict[str, list[dict]]:
        materials = {f'الفرقة {year}': [] for year in ('الأولى', 'الثانية', 'الثالثة', 'الرابعة')}
        with self._connect() as conn:
            rows = conn.execute('SELECT id, year, title, material_type, path_or_link FROM courses_materials ORDER BY id DESC').fetchall()
        for row in rows:
            if row[1] in materials:
                materials[row[1]].append({'id': row[0], 'title': row[2], 'type': row[3], 'link': row[4]})
        return materials

    def doctors(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT name, title, cv, schedules FROM users WHERE role='doctor'").fetchall()
        return [
            {'name': row[0], 'title': row[1], 'cv': row[2], 'schedules': json.loads(row[3]) if row[3] else []}
            for row in rows
        ]

    def find_user(self, code: str, role: str | None = None) -> dict | None:
        query = 'SELECT code, name, role, password FROM users WHERE code=?'
        values: tuple = (code,)
        if role:
            query += ' AND role=?'
            values = (code, role)
        with self._connect() as conn:
            row = conn.execute(query, values).fetchone()
        return None if row is None else {'code': row[0], 'name': row[1], 'role': row[2], 'password': row[3] or ''}

    def update_password(self, code: str, password_hash: str) -> None:
        with self._connect() as conn:
            conn.execute('UPDATE users SET password=? WHERE code=?', (password_hash, code))

    def dashboard_data(self, user_code: str, role: str) -> dict:
        """Return only the template context appropriate for the signed-in role."""
        with self._connect() as conn:
            if role == 'student':
                row = conn.execute(
                    'SELECT name, department, year, attendance, grades FROM users WHERE code=?', (user_code,)
                ).fetchone()
                if row is None:
                    return {}
                return {'user': {
                    'name': row[0], 'department': row[1], 'year': row[2], 'attendance': row[3],
                    'grades': json.loads(row[4]) if row[4] else {},
                }}
            if role == 'doctor':
                row = conn.execute('SELECT name, title, cv, schedules FROM users WHERE code=?', (user_code,)).fetchone()
                if row is None:
                    return {}
                announcements = conn.execute(
                    'SELECT id, content, expiry_datetime FROM announcements WHERE created_by_code=?', (user_code,)
                ).fetchall()
                return {'user': {
                    'name': row[0], 'title': row[1], 'cv': row[2], 'schedules': json.loads(row[3]) if row[3] else [],
                }, 'my_announcements': [{'id': item[0], 'content': item[1], 'expiry': item[2]} for item in announcements]}
            if role == 'admin':
                users = conn.execute('SELECT code, name, role, year, attendance FROM users').fetchall()
                announcements = conn.execute('SELECT id, content, created_by_name, expiry_datetime FROM announcements').fetchall()
                materials = conn.execute(
                    'SELECT id, year, title, material_type, path_or_link FROM courses_materials ORDER BY id DESC'
                ).fetchall()
                return {
                    'users': [{'code': row[0], 'name': row[1], 'role': row[2], 'year': row[3], 'attendance': row[4]} for row in users],
                    'all_announcements': [{'id': row[0], 'content': row[1], 'author': row[2], 'expiry': row[3]} for row in announcements],
                    'all_materials': [{'id': row[0], 'year': row[1], 'title': row[2], 'type': row[3], 'link': row[4]} for row in materials],
                }
        return {}

    def add_announcement(self, content: str, created_by_code: str, created_by_name: str, expiry: str) -> None:
        with self._connect() as conn:
            conn.execute(
                '''INSERT INTO announcements (content, created_by_code, created_by_name, expiry_datetime)
                   VALUES (?, ?, ?, ?)''',
                (content, created_by_code, created_by_name, expiry),
            )

    def add_material(self, year: str, title: str, material_type: str, path_or_link: str) -> None:
        with self._connect() as conn:
            conn.execute(
                'INSERT INTO courses_materials (year, title, material_type, path_or_link) VALUES (?, ?, ?, ?)',
                (year, title, material_type, path_or_link),
            )

    def delete_material(self, material_id: int) -> dict | None:
        with self._connect() as conn:
            row = conn.execute('SELECT material_type, path_or_link FROM courses_materials WHERE id=?', (material_id,)).fetchone()
            conn.execute('DELETE FROM courses_materials WHERE id=?', (material_id,))
        return None if row is None else {'type': row[0], 'link': row[1]}

    def update_announcement(self, announcement_id: int, content: str, expiry: str, actor_code: str, is_admin: bool) -> bool:
        with self._connect() as conn:
            if is_admin:
                result = conn.execute(
                    'UPDATE announcements SET content=?, expiry_datetime=? WHERE id=?', (content, expiry, announcement_id)
                )
            else:
                result = conn.execute(
                    '''UPDATE announcements SET content=?, expiry_datetime=?
                       WHERE id=? AND created_by_code=?''',
                    (content, expiry, announcement_id, actor_code),
                )
        return result.rowcount > 0

    def delete_announcement(self, announcement_id: int, actor_code: str, is_admin: bool) -> bool:
        with self._connect() as conn:
            if is_admin:
                result = conn.execute('DELETE FROM announcements WHERE id=?', (announcement_id,))
            else:
                result = conn.execute(
                    'DELETE FROM announcements WHERE id=? AND created_by_code=?', (announcement_id, actor_code)
                )
        return result.rowcount > 0

    def save_grade(self, student_code: str, subject: str, grade: dict) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT grades FROM users WHERE code=? AND role='student'", (student_code,)).fetchone()
            if row is None:
                return False
            grades = json.loads(row[0]) if row[0] else {}
            grades[subject] = grade
            conn.execute('UPDATE users SET grades=? WHERE code=?', (json.dumps(grades), student_code))
        return True

    def import_users(self, rows, role_type: str, password_transform) -> int:
        """Import normalized dataframe rows and return the number of saved users."""
        saved = 0
        with self._connect() as conn:
            for row in rows:
                code = str(row.get('code', '')).split('.')[0]
                password = str(row.get('password', '')).split('.')[0]
                name = str(row.get('name', ''))
                if not code or not password or not name:
                    continue
                if role_type == 'student':
                    conn.execute(
                        '''INSERT OR REPLACE INTO users (code, password, name, role, department, year, attendance, grades)
                           VALUES (?, ?, ?, 'student', ?, ?, ?, ?)''',
                        (code, password_transform(password), name,
                         str(row.get('department', 'هندسة الالكترونيات والاتصالات')),
                         str(row.get('year', 'الفرقة الرابعة')), int(row.get('attendance', 90)), json.dumps({})),
                    )
                    saved += 1
                elif role_type == 'doctor':
                    conn.execute(
                        '''INSERT OR REPLACE INTO users (code, password, name, role, title, cv, schedules)
                           VALUES (?, ?, ?, 'doctor', ?, ?, ?)''',
                        (code, password_transform(password), name, str(row.get('title', 'دكتور')),
                         str(row.get('cv', 'عضو هيئة تدريس بالقسم الدراسي')),
                         json.dumps([str(row.get('schedule', 'محاضرة الأسبوع القادم الساعة 10 صباحاً'))])),
                    )
                    saved += 1
        return saved

    def delete_user(self, code: str) -> bool:
        with self._connect() as conn:
            result = conn.execute('DELETE FROM users WHERE code=?', (code,))
        return result.rowcount > 0
