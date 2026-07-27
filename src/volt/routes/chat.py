"""Voice conversation and command-management routes."""

from __future__ import annotations

import os
import threading

from flask import Blueprint, jsonify, request

from ..ai.language import detect_language
from ..repositories.robot_repository import RobotRepository
from ..services.intent_service import IntentEngine, SafetyValidator


def create_chat_blueprint(
    repository: RobotRepository,
    speech_recognizer,
    record_audio,
    transcribe,
    command_matcher,
    ask_ai,
    speak,
    log_chat,
    current_session_id,
    qwen_client,
    logger,
    robot_manager=None,
) -> Blueprint:
    chat = Blueprint('chat', __name__)
    intent_engine = IntentEngine()
    safety = SafetyValidator()
    voice_state = {'phase': 'idle', 'transcript': '', 'language': '', 'intent': '', 'microphone_level': 0}

    def speak_in_background(text: str, language: str) -> None:
        """Do not make the browser wait for the whole local TTS playback."""
        threading.Thread(target=speak, args=(text, language), daemon=True, name='volt-chat-tts').start()

    def answer_text(text: str, language: str = 'auto') -> tuple[str, str, dict | None]:
        """Qwen is the primary responder; stored question/answer pairs are not used."""
        text = text.strip()
        language = detect_language(text, 'en' if language == 'auto' else language)
        ai_answer, suggested_tool, response_language = ask_ai(text, language)
        if ai_answer:
            return ai_answer, response_language, suggested_tool
        response = (
            'لا أستطيع الوصول إلى الذكاء الاصطناعي الآن. تأكد من إعدادات Qwen ثم حاول مرة أخرى.'
            if language == 'ar' else 'I cannot reach the AI service right now. Check the Qwen settings and try again.'
        )
        return response, language, None

    def response_payload(text: str, language: str, suggested_tool: dict | None) -> dict:
        speak_in_background(text, language)
        return {
            'robot_answered': text, 'lang': language,
            'browser_speak': False, 'internet_online': False, 'tts_engine': 'local-system',
            'suggested_tool': suggested_tool,
        }

    def execute_offline_intent(text: str, language: str) -> tuple[str, dict | None]:
        """Start safe navigation before generating a conversational answer."""
        intent = intent_engine.parse(text, repository.list_locations())
        voice_state['intent'] = intent.name
        safe, message = safety.validate(intent)
        if not safe:
            return message, None
        if robot_manager is None or intent.name == 'chat':
            return '', None
        if intent.name == 'stop':
            robot_manager.cancel()
            return ('تم إيقاف الروبوت.' if language == 'ar' else 'Robot stopped.'), {'tool': 'stop_robot', 'arguments': {}}
        if intent.name == 'return':
            started, task = robot_manager.start_return('voice')
            return ('بدأ الروبوت العودة إلى نقطة البداية.' if started else task), None
        if intent.name == 'move':
            location = repository.get_location(intent.location_id)
            arrival = (
                f'تم الوصول إلى {location["name"]}. هل تريد أن أنتظر هنا أم أعود إلى نقطة البداية؟'
                if language == 'ar' else
                f'Arrived at {location["name"]}. Would you like me to wait here or return to the starting point?'
            )
            started, task = robot_manager.start_move(location['id'], arrival, 'voice')
            if started:
                return (f'بدأت الحركة إلى {location["name"]}.' if language == 'ar' else f'Starting movement to {location["name"]}.'), None
            return task, None
        return '', None

    @chat.route('/get-questions')
    def get_questions():
        return jsonify(repository.list_commands())

    @chat.route('/save-settings', methods=['POST'])
    def save_settings():
        data = request.get_json(silent=True) or {}
        question, answer = data.get('question', '').strip().lower(), data.get('answer', '').strip()
        if question and answer:
            repository.save_command(question, answer, data.get('id'))
        return jsonify({'status': 'success'})

    @chat.route('/delete-question/<int:question_id>', methods=['DELETE'])
    def delete_question(question_id: int):
        repository.delete_command(question_id)
        return jsonify({'status': 'success'})

    @chat.route('/trigger-local-record', methods=['POST'])
    def trigger_local_record():
        data = request.get_json(silent=True) or {}
        language = 'auto'
        filename = None
        try:
            voice_state.update(phase='listening', transcript='', language='', intent='')
            logger.info('Listening for an automatically detected voice command')
            filename = record_audio()
            voice_state['phase'] = 'recognizing'
            transcript = transcribe(speech_recognizer, filename)
            if isinstance(transcript, str):  # test/fake compatibility
                text, language = transcript, detect_language(transcript, 'en')
            else:
                text, language = transcript.text, transcript.language
            voice_state.update(transcript=text, language=language)
        except Exception:
            logger.exception('Local voice capture/transcription failed')
            text = ''

        if text:
            voice_state['phase'] = 'thinking'
            response, suggested_tool = execute_offline_intent(text, language)
            if not response:
                response, language, suggested_tool = answer_text(text, language)
        else:
            language = 'en'
            text = 'No clear audio detected'
            response = 'Please speak clearly near the microphone.'
            suggested_tool = None

        if filename and os.path.exists(filename):
            try:
                os.remove(filename)
            except OSError:
                logger.warning('Could not remove temporary audio file %s', filename)
        log_chat('user', text, language)
        log_chat('assistant', response, language)
        voice_state['phase'] = 'speaking'
        return jsonify({'user_said': text, **response_payload(response, language, suggested_tool)})

    @chat.route('/api/chat', methods=['POST'])
    def text_chat():
        data = request.get_json(silent=True) or {}
        text = str(data.get('text', '')).strip()
        if not text:
            return jsonify({'status': 'error', 'message': 'Message is required.'}), 400
        if len(text) > 600:
            return jsonify({'status': 'error', 'message': 'Message is too long.'}), 400
        language = detect_language(text, 'en')
        response, suggested_tool = execute_offline_intent(text, language)
        if not response:
            response, language, suggested_tool = answer_text(text, language)
        log_chat('user', text, language)
        log_chat('assistant', response, language)
        return jsonify({'user_said': text, **response_payload(response, language, suggested_tool)})

    @chat.route('/api/ai-status')
    def ai_status():
        return jsonify({'enabled': qwen_client.configured, 'model': qwen_client.model if qwen_client.configured else None})

    @chat.route('/api/dashboard/status')
    def dashboard_status():
        try:
            import psutil
            cpu_usage, ram_usage = psutil.cpu_percent(), psutil.virtual_memory().percent
        except Exception:
            cpu_usage = ram_usage = None
        task = robot_manager.status().get('task') if robot_manager else None
        return jsonify({
            **voice_state, 'cpu_usage': cpu_usage, 'ram_usage': ram_usage,
            'current_task': task, 'logs': repository.recent_robot_logs(10),
        })

    @chat.route('/api/chat-history')
    def chat_history():
        return jsonify(repository.recent_chat_messages(current_session_id()))

    @chat.route('/api/chat-history', methods=['DELETE'])
    def clear_chat_history():
        deleted = repository.delete_chat_history(current_session_id())
        return jsonify({'status': 'success', 'deleted': deleted})

    @chat.route('/trigger-snooze-voice', methods=['POST'])
    def trigger_snooze_voice():
        text = 'Hi, I am VOLT, your AI educational robot assistant. Welcome to Department of Communications and Electronics Engineering.'
        speak_in_background(text, 'en')
        return jsonify({'status': 'success'})

    return chat
