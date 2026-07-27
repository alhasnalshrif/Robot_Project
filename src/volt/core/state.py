"""Validated conversational state machine for the local voice pipeline."""

from __future__ import annotations

from enum import Enum
from threading import Lock


class VoiceState(str, Enum):
    IDLE = 'idle'
    LISTENING = 'listening'
    RECOGNIZING = 'recognizing'
    THINKING = 'thinking'
    MOVING = 'moving'
    SPEAKING = 'speaking'
    ARRIVED = 'arrived'
    ERROR = 'error'


ALLOWED_TRANSITIONS = {
    VoiceState.IDLE: {VoiceState.LISTENING, VoiceState.THINKING, VoiceState.ARRIVED},
    VoiceState.LISTENING: {VoiceState.RECOGNIZING, VoiceState.ERROR},
    VoiceState.RECOGNIZING: {VoiceState.THINKING, VoiceState.ERROR},
    VoiceState.THINKING: {VoiceState.MOVING, VoiceState.SPEAKING, VoiceState.ERROR},
    VoiceState.MOVING: {VoiceState.ARRIVED, VoiceState.ERROR},
    VoiceState.ARRIVED: {VoiceState.SPEAKING, VoiceState.IDLE},
    VoiceState.SPEAKING: {VoiceState.IDLE, VoiceState.MOVING, VoiceState.ERROR},
    VoiceState.ERROR: {VoiceState.IDLE, VoiceState.LISTENING},
}


class VoiceStateMachine:
    def __init__(self):
        self._state = VoiceState.IDLE
        self._lock = Lock()

    @property
    def state(self) -> VoiceState:
        with self._lock:
            return self._state

    def transition(self, target: VoiceState) -> bool:
        with self._lock:
            if target == self._state:
                return True
            if target not in ALLOWED_TRANSITIONS[self._state]:
                return False
            self._state = target
            return True

    def reset(self) -> None:
        with self._lock:
            self._state = VoiceState.IDLE
