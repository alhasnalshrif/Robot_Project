"""Flask application factory for VOLT.

The factory only wires already-created components.  Tests can inject small
fakes and therefore never need a microphone, Whisper model, Piper voice, or ESP32.
"""

from __future__ import annotations

import os

from flask import Flask, render_template

from .routes.chat import create_chat_blueprint
from .routes.portal import create_portal_blueprint
from .routes.robot import create_robot_blueprint
from .routes.knowledge import create_knowledge_blueprint


def create_app(settings, components: dict, config_override: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.secret_key = settings.secret_key or os.urandom(32)
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        MAX_CONTENT_LENGTH=settings.max_upload_bytes,
    )
    if config_override:
        app.config.update(config_override)

    repository = components['robot_repository']
    portal_repository = components['portal_repository']
    app.register_blueprint(create_portal_blueprint(
        portal_repository, components['base_dir'], components['allowed_upload_extensions']
    ))
    app.register_blueprint(create_robot_blueprint(
        repository, components['robot_manager'], components['transport'], components['logger']
    ))
    if components.get('knowledge_store') and components.get('event_bus'):
        app.register_blueprint(create_knowledge_blueprint(
            components['knowledge_store'], components['knowledge_upload_dir'], components['event_bus']
        ))
    app.register_blueprint(create_chat_blueprint(
        repository,
        components.get('speech_recognizer'),
        components['record_audio'],
        components['transcribe'],
        components['ask_ai'],
        components['speak'],
        components['log_chat'],
        components['current_session_id'],
        components['qwen_client'],
        components['logger'],
        components.get('robot_manager'),
        components.get('tool_registry'),
        components.get('tool_planner'),
        components.get('event_bus'),
        components.get('knowledge_store'),
        components.get('performance_metrics'),
    ))

    @app.route('/')
    def main_page():
        return render_template('main.html')

    @app.route('/page2')
    def page_two():
        return render_template('robot_chat.html')

    @app.route('/navigation')
    def navigation_page():
        return render_template('robot_navigation.html')

    @app.route('/debug')
    def debug_page():
        return render_template('debug.html')

    return app
