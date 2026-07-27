from volt.database import initialize_databases
from volt.repositories.portal_repository import PortalRepository
from volt.repositories.robot_repository import RobotRepository


def test_initialize_databases_creates_both_schemas(tmp_path):
    robot = RobotRepository(str(tmp_path / 'robot.db'))
    portal = PortalRepository(str(tmp_path / 'portal.db'))

    initialize_databases(robot, portal, initial_admin_password='test-password')

    assert robot.get_voice_speed() == 150
    admin = portal.find_user('admin', 'admin')
    assert admin is not None
    assert admin['password'] != 'test-password'
