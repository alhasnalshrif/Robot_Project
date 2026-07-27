import sqlite3

from volt.repositories.portal_repository import PortalRepository


def test_portal_read_models(tmp_path):
    path = tmp_path / 'portal.db'
    with sqlite3.connect(path) as conn:
        conn.executescript('''
            CREATE TABLE announcements (id INTEGER PRIMARY KEY, content TEXT, created_by_name TEXT, expiry_datetime TEXT);
            CREATE TABLE courses_materials (id INTEGER PRIMARY KEY, year TEXT, title TEXT, material_type TEXT, path_or_link TEXT);
            CREATE TABLE users (code TEXT PRIMARY KEY, name TEXT, role TEXT, title TEXT, cv TEXT, schedules TEXT);
            INSERT INTO announcements VALUES (1, 'Welcome', 'Admin', '2999-01-01T00:00');
            INSERT INTO courses_materials VALUES (1, 'الفرقة الأولى', 'Signals', 'link', 'https://example.test');
            INSERT INTO users VALUES ('d1', 'د. فولت', 'doctor', 'دكتور', 'Bio', '["Sun 9"]');
        ''')
    repository = PortalRepository(str(path))
    assert repository.active_announcements()[0]['content'] == 'Welcome'
    assert repository.materials_by_year()['الفرقة الأولى'][0]['title'] == 'Signals'
    assert repository.doctors()[0]['schedules'] == ['Sun 9']


def test_portal_repository_writes_and_role_data(tmp_path):
    path = tmp_path / 'portal.db'
    repository = PortalRepository(str(path))
    repository.ensure_schema('hashed-admin-password')

    with sqlite3.connect(path) as conn:
        conn.execute(
            '''INSERT INTO users (code, password, name, role, department, year, attendance, grades)
               VALUES (?, ?, ?, 'student', ?, ?, ?, ?)''',
            ('s1', 'password', 'Student', 'ECE', 'الفرقة الأولى', 91, '{}'),
        )
        conn.execute(
            "INSERT INTO users (code, password, name, role, title, cv, schedules) VALUES (?, ?, ?, 'doctor', ?, ?, ?)",
            ('d1', 'password', 'Doctor', 'دكتور', 'Bio', '[]'),
        )

    assert repository.find_user('s1', 'student')['name'] == 'Student'
    assert repository.save_grade('s1', 'Signals', {'final': 80})
    assert repository.dashboard_data('s1', 'student')['user']['grades']['Signals']['final'] == 80

    repository.add_announcement('Doctor announcement', 'd1', 'Doctor', '')
    doctor_data = repository.dashboard_data('d1', 'doctor')
    announcement_id = doctor_data['my_announcements'][0]['id']
    assert repository.update_announcement(announcement_id, 'Updated', '', 'd1', False)
    assert not repository.update_announcement(announcement_id, 'No', '', 'other', False)
    assert repository.delete_announcement(announcement_id, 'd1', False)

    repository.add_material('الفرقة الأولى', 'Signals PDF', 'file', '/static/uploads/signals.pdf')
    material = repository.delete_material(1)
    assert material == {'type': 'file', 'link': '/static/uploads/signals.pdf'}
    assert repository.delete_user('s1')
