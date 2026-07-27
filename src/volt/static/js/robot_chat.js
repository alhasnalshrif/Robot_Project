const conversation = document.getElementById('conversation');
const welcome = document.getElementById('welcome');
const form = document.getElementById('chat-form');
const input = document.getElementById('message-input');
const sendButton = document.getElementById('send-button');
const micButton = document.getElementById('mic-button');
const voiceStatus = document.getElementById('voice-status');
let recording = false;
let mediaRecorder = null;
let microphoneStream = null;
let audioChunks = [];

function escapeTime() { return new Date().toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'}); }
function addMessage(role, text, pending = false) {
    welcome.classList.add('hidden');
    const message = document.createElement('article');
    message.className = `message ${role}${pending ? ' pending' : ''}`;
    const avatar = document.createElement('div'); avatar.className = 'message-avatar'; avatar.textContent = role === 'user' ? 'YOU' : 'V';
    const content = document.createElement('div');
    const bubble = document.createElement('div'); bubble.className = `bubble${pending ? ' typing' : ''}`; bubble.textContent = text;
    const meta = document.createElement('div'); meta.className = 'message-meta'; meta.textContent = pending ? '' : escapeTime();
    content.append(bubble, meta); message.append(avatar, content); conversation.append(message);
    message.scrollIntoView({behavior: 'smooth', block: 'end'}); return message;
}
function setBusy(busy) { sendButton.disabled = busy; micButton.disabled = busy; input.disabled = busy; }
async function sendText(text) {
    const clean = text.trim(); if (!clean) return;
    addMessage('user', clean); input.value = ''; setBusy(true);
    const typing = addMessage('assistant', 'VOLT is thinking…', true);
    try {
        const response = await fetch('/api/chat', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({text:clean, lang:'auto'})});
        const data = await response.json(); if (!response.ok) throw new Error(data.message || 'Request failed');
        typing.remove(); addMessage('assistant', data.robot_answered);
    } catch (error) { typing.remove(); addMessage('assistant', `Error: ${error.message}`); }
    finally { setBusy(false); input.focus(); }
}
form.addEventListener('submit', event => { event.preventDefault(); sendText(input.value); });
document.querySelectorAll('[data-prompt]').forEach(button => button.addEventListener('click', () => sendText(button.dataset.prompt)));
document.getElementById('new-chat').addEventListener('click', async () => { await fetch('/api/chat-history', {method:'DELETE'}); document.querySelectorAll('.message').forEach(item => item.remove()); welcome.classList.remove('hidden'); input.focus(); });
document.getElementById('clear-history').addEventListener('click', () => document.getElementById('new-chat').click());
async function recordVoice() {
    if (recording && mediaRecorder) {
        mediaRecorder.stop();
        return;
    }
    recording = true; micButton.classList.add('listening'); voiceStatus.hidden = false;
    try {
        if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('Browser microphone recording is unavailable.');
        microphoneStream = await navigator.mediaDevices.getUserMedia({audio: true});
        audioChunks = [];
        mediaRecorder = new MediaRecorder(microphoneStream);
        mediaRecorder.ondataavailable = event => { if (event.data.size) audioChunks.push(event.data); };
        mediaRecorder.onstop = async () => {
            const mimeType = mediaRecorder.mimeType || 'audio/webm';
            const audio = new Blob(audioChunks, {type: mimeType});
            microphoneStream.getTracks().forEach(track => track.stop());
            mediaRecorder = null; microphoneStream = null; recording = false;
            micButton.classList.remove('listening'); setBusy(true);
            voiceStatus.innerHTML = '<span></span> 📝 Recognizing…';
            try {
                const formData = new FormData(); formData.append('audio', audio, 'voice.webm');
                const response = await fetch('/api/voice', {method: 'POST', body: formData});
                const data = await response.json(); if (!response.ok) throw new Error(data.message || 'Speech recognition failed');
                addMessage('user', data.user_said); addMessage('assistant', data.robot_answered);
            } catch (error) { addMessage('assistant', `Microphone error: ${error.message}`); }
            finally { setBusy(false); voiceStatus.hidden = true; }
        };
        voiceStatus.innerHTML = '<span></span> 🎤 Listening… click the microphone again when you finish.';
        mediaRecorder.start();
    } catch (error) {
        recording = false; micButton.classList.remove('listening'); voiceStatus.hidden = true;
        addMessage('assistant', `Microphone permission is required: ${error.message}`);
    }
}
micButton.addEventListener('click', recordVoice);
async function refreshRobotStatus() {
    try { const response = await fetch('/api/robot/status'); const data = await response.json(); const state = data.state || 'idle';
        document.getElementById('robot-state').textContent = state[0].toUpperCase() + state.slice(1);
        document.getElementById('robot-detail').textContent = data.connected ? (data.is_busy ? 'Robot is working' : 'Local robot connected') : 'Robot offline';
        const dot = document.getElementById('robot-dot'); dot.className = `presence-dot ${data.is_busy ? 'busy' : data.connected ? 'online' : ''}`;
    } catch (_) { document.getElementById('robot-state').textContent = 'Offline'; }
}
async function refreshDashboard() {
    try {
        const data = await (await fetch('/api/dashboard/status')).json();
        document.getElementById('dash-mic').textContent = data.microphone_level || 0;
        document.getElementById('dash-transcript').textContent = data.transcript || '—';
        document.getElementById('dash-language').textContent = data.language || '—';
        document.getElementById('dash-intent').textContent = data.intent || data.phase || '—';
        document.getElementById('dash-cpu').textContent = data.cpu_usage == null ? '—' : `${data.cpu_usage}%`;
        document.getElementById('dash-ram').textContent = data.ram_usage == null ? '—' : `${data.ram_usage}%`;
        const perf = data.performance || {};
        document.getElementById('dash-stt').textContent = perf.stt ? `${perf.stt.average_ms}ms` : '—';
        document.getElementById('dash-plan').textContent = perf.planning ? `${perf.planning.average_ms}ms` : '—';
    } catch (_) {}
}
async function loadHistory() { try { const messages = await (await fetch('/api/chat-history')).json(); messages.forEach(message => addMessage(message.role === 'user' ? 'user' : 'assistant', message.message)); } catch (_) {} }
loadHistory(); refreshRobotStatus(); refreshDashboard(); setInterval(refreshRobotStatus, 2500); setInterval(refreshDashboard, 1000);
