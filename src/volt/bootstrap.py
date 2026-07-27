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
from .ai.prompt_builder import PromptBuilder
from .ai.tool_registry import Tool, ToolRegistry
from .ai.planner import ToolPlanner
from .core.events import EventBus
from .core.metrics import PerformanceMetrics
from .knowledge.store import KnowledgeStore
from .robot.manager import RobotManager
from .speech.piper_tts import LocalTTS
from .speech.recorder import record_to_temp_wav
from .speech.stt import FasterWhisperSTT, transcribe_wav
from .repositories.robot_repository import RobotRepository
from .repositories.portal_repository import PortalRepository
from .services.intent_service import IntentEngine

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
knowledge_store = KnowledgeStore(settings.knowledge_db_path)
knowledge_store.ensure_schema()
event_bus = EventBus()
performance_metrics = PerformanceMetrics()
tool_registry = ToolRegistry()
tool_planner = ToolPlanner(IntentEngine())
prompt_builder = PromptBuilder()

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
    settings.whisper_model, cpu_threads=settings.whisper_cpu_threads,
    noise_reduction=settings.enable_noise_reduction,
)


def python_speak_pure_offline(text, lang):
    try:
        speed = robot_repository.get_voice_speed()
        local_tts.speak(text, lang, speed)
        logger.info("Local TTS completed for %s", lang)
    except Exception as e:
        logger.exception("Local TTS failed: %s", e)


def ask_qwen_fallback(text, language):
    """Optional answer-only fallback; local tools are planned independently."""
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
        system_prompt = prompt_builder.build(
            system_prompt + "\nAvailable robot locations:\n" + (locations_context or '- none') +
            "\nCurrent announcements:\n" + (announcements_context or '- none'),
            robot_state=robot_manager.status(), user_role=session.get('user_role'), history=history_context,
            tools=tool_registry.describe(), knowledge=knowledge_store.search(text, 4),
        )
        response = qwen_client.complete(system_prompt, text)
    except OSError:
        return None, None, detected_language
    finally:
        duration_ms = int((time.monotonic() - started_at) * 1000)
    if not response:
        log_ai_call('qwen', qwen_client.model, duration_ms, False)
        return None, None, detected_language
    log_ai_call('qwen', qwen_client.model, duration_ms, True)
    return response, None, detected_language


initialize_databases(robot_repository, portal_repository)


def log_robot_event(task, event):
    robot_repository.log_robot_event(task, event)
    event_bus.publish('robot.state_changed', task={
        'id': task.id, 'location_id': task.location_id, 'state': task.state.value,
        'description': task.description, 'error': task.error,
    }, event=event)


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


def register_tools():
    def move(arguments):
        location_id = arguments.get('location_id')
        location = robot_repository.get_location(location_id) if isinstance(location_id, int) else None
        if not location:
            return {'ok': False, 'message': 'Unknown or unsafe destination.'}
        language = arguments.get('language', 'en')
        arrival = (f'تم الوصول إلى {location["name"]}. هل تريد أن أنتظر هنا أم أعود إلى نقطة البداية؟'
                   if language == 'ar' else f'Arrived at {location["name"]}. Would you like me to wait here or return home?')
        started, result = robot_manager.start_move(location_id, arrival, 'planner', language)
        return {'ok': started, 'message': (f'بدأت الحركة إلى {location["name"]}.' if language == 'ar' else f'Starting movement to {location["name"]}.') if started else result,
                'task_id': result if started else None}

    def return_home(arguments):
        started, result = robot_manager.start_return('planner')
        return {'ok': started, 'message': 'بدأ الروبوت العودة إلى نقطة البداية.' if started else result}

    def stop(arguments):
        robot_manager.cancel()
        return {'ok': True, 'message': 'تم إيقاف الروبوت.'}

    def announcements(arguments):
        items = portal_repository.active_announcements()[:3]
        text = ' '.join(item['content'] for item in items) or 'لا توجد إعلانات نشطة.'
        return {'ok': True, 'message': text, 'data': items}

    def search_knowledge(arguments):
        matches = knowledge_store.search(str(arguments.get('query', '')), 5)
        if not matches:
            return {'ok': True, 'message': 'لا توجد معرفة محلية مطابقة.', 'data': []}
        return {'ok': True, 'message': ' '.join(item['text'][:280] for item in matches), 'data': matches}

    tool_registry.register(Tool('move_robot', 'Navigate safely to a known location', {'location_id': 'integer'}, move))
    tool_registry.register(Tool('return_robot', 'Return the robot to home', {}, return_home))
    tool_registry.register(Tool('stop_robot', 'Stop the active robot task', {}, stop))
    tool_registry.register(Tool('get_announcements', 'Read current department announcements', {}, announcements))
    tool_registry.register(Tool('search_knowledge', 'Search local campus documents using hybrid BM25 retrieval', {'query': 'string'}, search_knowledge))


register_tools()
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
    'ask_ai': ask_qwen_fallback,
    'speak': python_speak_pure_offline,
    'log_chat': log_chat_message,
    'current_session_id': current_chat_session_id,
    'qwen_client': qwen_client,
    'tool_registry': tool_registry,
    'tool_planner': tool_planner,
    'event_bus': event_bus,
    'performance_metrics': performance_metrics,
    'knowledge_store': knowledge_store,
    'knowledge_upload_dir': BASE_DIR / 'runtime' / 'knowledge_uploads',
})


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=settings.server_port)
