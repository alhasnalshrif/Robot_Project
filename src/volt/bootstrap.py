import os
import time
import logging
from logging.handlers import RotatingFileHandler
from uuid import uuid4
from flask import session
from .bluetooth_manager import BluetoothRobot
from .config import Settings, BASE_DIR
from .application import create_app
from .database import initialize_databases
from .ai.language import detect_language
from .ai.qwen import QwenClient
from .ai.tools import parse_tool_request
from .robot.manager import RobotManager
from .speech.piper_tts import LocalTTS
from .speech.recorder import record_to_temp_wav
from .speech.stt import FasterWhisperSTT, transcribe_wav
from .services.conversation_service import match_command
from .repositories.robot_repository import RobotRepository
from .repositories.portal_repository import PortalRepository

# منفذ السيريال للروبوت/ESP32.
# - على ويندوز: الافتراضي 'COM4' (السلوك الأصلي).
# - على ماك/لينكس أو لو الديبايس مش موجود: نخليه None
#   علشان BluetoothRobot يدخل وضع المحاكاة (Simulation) من غير هاردوير.
# - ممكن تتجاوزه عبر متغير البيئة ROBOT_PORT.
settings = Settings()
ROBOT_PORT = settings.robot_port

robot = BluetoothRobot(port=ROBOT_PORT)


def establish_persistent_connection():
    if not hasattr(establish_persistent_connection, "connected"):
        if robot.connect():
            establish_persistent_connection.connected = True
            if robot.simulate:
                print("✅ Simulation mode active (no ESP32 connected).")
            else:
                print("✅ Persistent connection established successfully.")
        else:
            print("❌ Failed to establish persistent connection.")


establish_persistent_connection()

ALLOWED_UPLOAD_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.gif', '.webp'}
DB_PATH = settings.robot_db_path
PORTAL_DB_PATH = settings.portal_db_path
robot_repository = RobotRepository(DB_PATH)
portal_repository = PortalRepository(PORTAL_DB_PATH)

log_dir = BASE_DIR / 'runtime' / 'logs'
log_dir.mkdir(exist_ok=True)
logger = logging.getLogger('volt')
logger.setLevel(logging.INFO)
if not logger.handlers:
    formatter = logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s')
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    file_handler = RotatingFileHandler(log_dir / 'volt.log', maxBytes=1_000_000, backupCount=3, encoding='utf-8')
    file_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)


local_tts = LocalTTS(
    settings.piper_ar_model,
    settings.piper_en_model,
    ar_engine=settings.ar_tts_engine,
    ar_system_voice=settings.ar_system_voice,
)
qwen_client = QwenClient(settings.qwen_base_url, settings.qwen_api_key, settings.qwen_model, settings.qwen_timeout)

whisper_recognizer = FasterWhisperSTT(
    settings.whisper_model, cpu_threads=settings.whisper_cpu_threads
)


def python_speak_online_gtts(text, lang):
    """Compatibility wrapper: VOLT now always speaks locally."""
    python_speak_pure_offline(text, lang)


def python_speak_pure_offline(text, lang):
    try:
        speed = robot_repository.get_voice_speed()
        local_tts.speak(text, lang, speed)
        logger.info("Local TTS completed for %s", lang)
    except Exception as e:
        logger.exception("Local TTS failed: %s", e)


def ask_qwen_fallback(text, language):
    """Optional answer-only fallback; tool proposals are returned, never executed here."""
    if not qwen_client.configured:
        return None, None, language
    detected_language = detect_language(text, language)
    prompt_name = 'system_ar.md' if detected_language == 'ar' else 'system_en.md'
    started_at = time.monotonic()
    try:
        system_prompt = (BASE_DIR / 'src' / 'volt' / 'prompts' / prompt_name).read_text(encoding='utf-8')
        locations = robot_repository.list_locations()
        locations_context = '\n'.join(f"- id={location['id']}: {location['name']}" for location in locations)
        announcements = portal_repository.active_announcements()
        announcements_context = '\n'.join(f"- {announcement['content']}" for announcement in announcements[:10])
        history_context = get_recent_chat_context()
        system_prompt += (
            "\nAvailable robot locations (use the exact id for move_robot):\n"
            f"{locations_context or '- No locations registered.'}\n"
            "Current department announcements:\n"
            f"{announcements_context or '- No active announcements.'}\n"
            "For a move request use only move_robot with {\"location_id\": integer}.\n"
            f"Recent conversation:\n{history_context}"
        )
        response = qwen_client.complete(system_prompt, text)
    except OSError:
        return None, None, detected_language
    finally:
        duration_ms = int((time.monotonic() - started_at) * 1000)
    if not response:
        log_ai_call('qwen', qwen_client.model, duration_ms, False)
        return None, None, detected_language
    tool_request = parse_tool_request(response)
    log_ai_call('qwen', qwen_client.model, duration_ms, True, tool_request.name if tool_request else None)
    if tool_request:
        return tool_request.message, {'tool': tool_request.name, 'arguments': tool_request.arguments}, detected_language
    return response, None, detected_language


initialize_databases(robot_repository, portal_repository)


def log_robot_event(task, event):
    robot_repository.log_robot_event(task, event)


def current_chat_session_id():
    if 'chat_session_id' not in session:
        session['chat_session_id'] = uuid4().hex
    return session['chat_session_id']


def log_chat_message(role, message, language):
    if not message:
        return
    robot_repository.add_chat_message(current_chat_session_id(), role, message, language)


def get_recent_chat_context(limit=8):
    return robot_repository.recent_chat_context(current_chat_session_id(), limit)


def log_ai_call(provider, model, duration_ms, success, tool_name=None):
    robot_repository.log_ai_call(current_chat_session_id(), provider, model, duration_ms, success, tool_name)

robot_manager = RobotManager(
    robot,
    python_speak_pure_offline,
    outbound_timeout=settings.robot_outbound_timeout,
    return_timeout=settings.robot_return_timeout,
    event_callback=log_robot_event,
    auto_return=settings.robot_auto_return,
)
if not settings.secret_key:
    logger.warning('SECRET_KEY is not configured. Sessions reset on restart.')

app = create_app(settings, {
    'base_dir': BASE_DIR / 'src' / 'volt',
    'allowed_upload_extensions': ALLOWED_UPLOAD_EXTENSIONS,
    'robot_repository': robot_repository,
    'portal_repository': portal_repository,
    'robot_manager': robot_manager,
    'transport': robot,
    'logger': logger,
    'speech_recognizer': whisper_recognizer,
    'record_audio': lambda: record_to_temp_wav(
        max_seconds=settings.voice_max_record_seconds,
        silence_seconds=settings.voice_silence_seconds,
    ),
    'transcribe': transcribe_wav,
    'command_matcher': match_command,
    'ask_ai': ask_qwen_fallback,
    'speak': python_speak_pure_offline,
    'log_chat': log_chat_message,
    'current_session_id': current_chat_session_id,
    'qwen_client': qwen_client,
})


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=settings.server_port)
