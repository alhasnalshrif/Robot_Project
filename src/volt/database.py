"""Single database bootstrap for VOLT.

Schema ownership is deliberately kept in the repositories.  This module only
coordinates their initialization so command-line setup and Flask startup use
the exact same migrations.
"""

from __future__ import annotations

import os

from werkzeug.security import generate_password_hash

from .config import Settings
from .repositories.portal_repository import PortalRepository
from .repositories.robot_repository import RobotRepository


def initialize_databases(
    robot_repository: RobotRepository,
    portal_repository: PortalRepository,
    initial_admin_password: str | None = None,
) -> None:
    """Initialize both SQLite databases without adding demo users or data."""
    robot_repository.ensure_schema()
    password = initial_admin_password or os.getenv('INITIAL_ADMIN_PASSWORD', 'admin')
    portal_repository.ensure_schema(generate_password_hash(password))


def init_portal_db() -> None:
    """Backward-compatible command-line entry point for the portal schema."""
    settings = Settings()
    portal_repository = PortalRepository(settings.portal_db_path)
    portal_repository.ensure_schema(
        generate_password_hash(os.getenv('INITIAL_ADMIN_PASSWORD', 'admin'))
    )


if __name__ == '__main__':
    settings = Settings()
    initialize_databases(
        RobotRepository(settings.robot_db_path),
        PortalRepository(settings.portal_db_path),
    )
    print('✅ VOLT databases initialized successfully.')
