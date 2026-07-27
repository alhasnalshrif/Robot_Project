"""Voice/text orchestration built from local state, tools, events, and RAG."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

from flask import Blueprint, jsonify, request

from ..ai.language import detect_language
from ..core.state import VoiceState, VoiceStateMachine


def create_chat_blueprint(repository, speech_recognizer, record_audio, transcribe, ask_ai, speak,
                          log_chat, current_session_id, qwen_client, logger, robot_manager=None,
                          tool_registry=None, planner=None, event_bus=None, knowledge_store=None,
                          performance_metrics=None) -> Blueprint:
    chat = Blueprint('chat', __name__)
    machine = VoiceStateMachine()
    debug = {'transcript': '', 'language': '', 'intent': '', 'plan': [], 'selected_tool': None,
             'safety_decision': '', 'execution_ms': 0, 'llm_response': None, 'error': None}
    timeline: list[dict] = []
    action_history: list[dict] = []

    def trace(stage: str, **details) -> None:
        item = {'at': round(time.time(), 3), 'stage': stage, **details}
        timeline.append(item)
        del timeline[:-80]

    def set_state(target: VoiceState) -> None:
        if not machine.transition(target):
            machine.reset()
            machine.transition(target)
        if event_bus:
            event_bus.publish('voice.state_changed', state=machine.state.value)
        trace(target.value)

    def speak_in_background(text: str, language: str, resume_moving: bool = False) -> None:
        def run():
            started = time.monotonic()
            try:
                speak(text, language)
            finally:
                if performance_metrics:
                    performance_metrics.record('tts', (time.monotonic() - started) * 1000)
                if machine.state == VoiceState.SPEAKING:
                    if resume_moving and robot_manager and robot_manager.status().get('is_busy'):
                        set_state(VoiceState.MOVING)
                    else:
                        set_state(VoiceState.IDLE)
        threading.Thread(target=run, daemon=True, name='volt-chat-tts').start()

    def respond(text: str, language: str) -> dict:
        resume_moving = machine.state == VoiceState.MOVING
        set_state(VoiceState.SPEAKING)
        speak_in_background(text, language, resume_moving)
        return {'robot_answered': text, 'lang': language, 'browser_speak': False,
                'internet_online': False, 'tts_engine': 'piper'}

    def execute_plan(text: str, language: str) -> str | None:
        if not planner or not tool_registry:
            return None
        plan = planner.plan(text, repository.list_locations(), knowledge_store)
        debug['plan'] = [{'tool': item.tool, 'arguments': item.arguments, 'label': item.label} for item in plan]
        if not plan:
            return None
        messages = []
        for step in plan:
            debug['selected_tool'] = step.tool
            tool_started = time.monotonic()
            result = tool_registry.execute(step.tool, {**step.arguments, 'language': language})
            elapsed = (time.monotonic() - tool_started) * 1000
            if performance_metrics:
                performance_metrics.record('tool', elapsed)
            action_history.append({'at': round(time.time(), 3), 'tool': step.tool,
                                   'arguments': step.arguments, 'ok': result.get('ok', False),
                                   'duration_ms': round(elapsed, 1), 'message': result.get('message', '')})
            del action_history[:-80]
            trace('tool', tool=step.tool, duration_ms=round(elapsed, 1), ok=result.get('ok', False))
            if step.tool == 'search_knowledge':
                trace('knowledge', matches=len(result.get('data', [])))
            if not result.get('ok'):
                debug['safety_decision'] = result.get('message', 'Rejected')
                return result.get('message')
            messages.append(result.get('message', step.label))
            if step.tool == 'move_robot':
                set_state(VoiceState.MOVING)
        debug['intent'] = plan[0].tool
        debug['safety_decision'] = 'approved'
        return ' '.join(messages)

    def handle(text: str, language: str) -> tuple[str, str]:
        started = time.monotonic()
        debug.update(transcript=text, language=language, intent='', plan=[], selected_tool=None,
                     safety_decision='', execution_ms=0, llm_response=None, error=None)
        set_state(VoiceState.THINKING)
        trace('planner')
        planning_started = time.monotonic()
        response = execute_plan(text, language)
        if performance_metrics:
            performance_metrics.record('planning', (time.monotonic() - planning_started) * 1000)
        if response:
            debug['execution_ms'] = int((time.monotonic() - started) * 1000)
            if performance_metrics:
                performance_metrics.record('response_total', debug['execution_ms'])
            return response, language
        ai_answer, _tool, answer_language = ask_ai(text, language)
        debug['llm_response'] = ai_answer
        debug['execution_ms'] = int((time.monotonic() - started) * 1000)
        if performance_metrics:
            performance_metrics.record('response_total', debug['execution_ms'])
        if ai_answer:
            return ai_answer, answer_language
        context = knowledge_store.search(text, 2) if knowledge_store else []
        if context:
            excerpts = ' '.join(item['text'][:350] for item in context)
            return (f'وفقاً لملفات القسم: {excerpts}' if language == 'ar' else f'According to campus documents: {excerpts}'), language
        return ('لا أستطيع الوصول إلى الذكاء الاصطناعي الآن، ولا توجد وثيقة محلية مطابقة.'
                if language == 'ar' else 'The AI service is unavailable and no matching local document was found.'), language

    def voice_response(text: str, language: str) -> dict:
        """Complete one recognized utterance, regardless of its audio source."""
        if not text:
            return {'user_said': 'No clear audio detected', **respond('Please speak clearly near the microphone.', 'en')}
        response, language = handle(text, language)
        log_chat('user', text, language)
        log_chat('assistant', response, language)
        return {'user_said': text, **respond(response, language)}

    def transcribe_audio(path: str) -> tuple[str, str]:
        set_state(VoiceState.RECOGNIZING)
        stt_started = time.monotonic()
        transcript = transcribe(speech_recognizer, path)
        if performance_metrics:
            performance_metrics.record('stt', (time.monotonic() - stt_started) * 1000)
        text = transcript if isinstance(transcript, str) else transcript.text
        return text, detect_language(text, 'en') if isinstance(transcript, str) else transcript.language

    if event_bus:
        def on_robot_event(event):
            task = event.payload.get('task', {})
            state = task.get('state') if isinstance(task, dict) else None
            if state == 'arrived':
                set_state(VoiceState.ARRIVED)
                trace('arrived', task_id=task.get('id'))
        event_bus.subscribe('robot.state_changed', on_robot_event)

    @chat.route('/trigger-local-record', methods=['POST'])
    def trigger_local_record():
        filename = None
        try:
            set_state(VoiceState.LISTENING)
            filename = record_audio()
            text, language = transcribe_audio(filename)
        except Exception as error:
            logger.exception('Local voice capture/transcription failed')
            debug['error'] = str(error)
            set_state(VoiceState.ERROR)
            text, language = '', 'en'
        finally:
            if filename and os.path.exists(filename):
                os.remove(filename)
        return jsonify(voice_response(text, language))

    @chat.route('/api/voice', methods=['POST'])
    def browser_voice():
        """Recognize a browser-recorded WebM/WAV clip without server microphone access."""
        upload = request.files.get('audio')
        if not upload or not upload.filename:
            return jsonify({'status': 'error', 'message': 'Audio clip is required.'}), 400
        suffix = Path(upload.filename).suffix or '.webm'
        with NamedTemporaryFile(suffix=suffix, delete=False) as temporary:
            filename = temporary.name
        try:
            set_state(VoiceState.LISTENING)
            upload.save(filename)
            text, language = transcribe_audio(filename)
            return jsonify(voice_response(text, language))
        except Exception as error:
            logger.exception('Browser voice transcription failed')
            debug['error'] = str(error)
            set_state(VoiceState.ERROR)
            return jsonify({'status': 'error', 'message': 'Could not process the microphone recording.'}), 500
        finally:
            if os.path.exists(filename):
                os.remove(filename)

    @chat.route('/api/chat', methods=['POST'])
    def text_chat():
        text = str((request.get_json(silent=True) or {}).get('text', '')).strip()
        if not text or len(text) > 600:
            return jsonify({'status': 'error', 'message': 'A message of at most 600 characters is required.'}), 400
        language = detect_language(text, 'en')
        response, language = handle(text, language)
        log_chat('user', text, language)
        log_chat('assistant', response, language)
        return jsonify({'user_said': text, **respond(response, language)})

    @chat.route('/api/ai-status')
    def ai_status():
        return jsonify({'enabled': qwen_client.configured, 'model': qwen_client.model if qwen_client.configured else None})

    @chat.route('/api/benchmark/report')
    def benchmark_report():
        return jsonify(performance_metrics.benchmark_report() if performance_metrics else {
            'generated_at': time.time(), 'measurements': {}, 'summary': []
        })

    @chat.route('/api/debug/ai')
    def ai_debug():
        return jsonify({**debug, 'state': machine.state.value,
                        'tools': tool_registry.describe() if tool_registry else [],
                        'events': event_bus.recent(20) if event_bus else [],
                        'timeline': list(reversed(timeline)), 'action_history': list(reversed(action_history)),
                        'metrics': performance_metrics.snapshot() if performance_metrics else {}})

    @chat.route('/api/dashboard/status')
    def dashboard_status():
        try:
            import psutil
            cpu_usage, ram_usage = psutil.cpu_percent(), psutil.virtual_memory().percent
        except Exception:
            cpu_usage = ram_usage = None
        return jsonify({'phase': machine.state.value, 'transcript': debug['transcript'],
                        'language': debug['language'], 'intent': debug['intent'], 'microphone_level': 0,
                        'cpu_usage': cpu_usage, 'ram_usage': ram_usage,
                        'current_task': robot_manager.status().get('task') if robot_manager else None,
                        'logs': repository.recent_robot_logs(10),
                        'performance': performance_metrics.snapshot() if performance_metrics else {}})

    @chat.route('/api/chat-history')
    def chat_history():
        return jsonify(repository.recent_chat_messages(current_session_id()))

    @chat.route('/api/chat-history', methods=['DELETE'])
    def clear_chat_history():
        return jsonify({'status': 'success', 'deleted': repository.delete_chat_history(current_session_id())})

    return chat
