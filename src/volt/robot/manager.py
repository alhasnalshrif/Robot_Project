"""Thread-safe orchestration for one physical robot."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from threading import Lock, Thread
import time
from typing import Callable
from uuid import uuid4

from .commands import ARRIVED, HOME_REACHED, MOVE, RETURN_HOME


class RobotState(str, Enum):
    IDLE = "idle"
    OUTBOUND = "outbound"
    ARRIVED = "arrived"
    SPEAKING = "speaking"
    RETURNING = "returning"
    ERROR = "error"
    CANCELLED = "cancelled"


@dataclass
class RobotTask:
    id: str
    location_id: int | None
    description: str
    requested_by: str | None
    state: RobotState
    started_at: float
    language: str = "en"
    ended_at: float | None = None
    error: str | None = None


class RobotManager:
    def __init__(self, transport, speak: Callable[[str, str], None], outbound_timeout: float = 60, return_timeout: float = 60, event_callback: Callable[[RobotTask, str], None] | None = None, auto_return: bool = True):
        self.transport = transport
        self.speak = speak
        self.outbound_timeout = outbound_timeout
        self.return_timeout = return_timeout
        self._lock = Lock()
        self._cancel_requested = False
        self.current_task: RobotTask | None = None
        self.current_thread: Thread | None = None
        self.last_response: str | None = None
        self.event_callback = event_callback
        self.auto_return = auto_return

    def start_move(self, location_id: int, description: str, requested_by: str | None = None, language: str = "en") -> tuple[bool, str]:
        with self._lock:
            if self.current_task and self.current_task.state not in {RobotState.IDLE, RobotState.ERROR, RobotState.CANCELLED}:
                return False, "Robot is busy."
            task = RobotTask(str(uuid4()), location_id, description, requested_by, RobotState.OUTBOUND, time.time(), language)
            self.current_task = task
            self._cancel_requested = False
            self.current_thread = Thread(target=self._run_task, args=(task,), daemon=True, name=f"robot-task-{task.id}")
            self.current_thread.start()
        self._emit(task, "task_started")
        return True, task.id

    def start_return(self, requested_by: str | None = None) -> tuple[bool, str]:
        with self._lock:
            if self.current_task and self.current_task.state not in {RobotState.IDLE, RobotState.ERROR, RobotState.CANCELLED}:
                return False, "Robot is busy."
            task = RobotTask(str(uuid4()), None, '', requested_by, RobotState.RETURNING, time.time())
            self.current_task = task
            self._cancel_requested = False
            self.current_thread = Thread(target=self._run_return, args=(task,), daemon=True, name=f"robot-return-{task.id}")
            self.current_thread.start()
        self._emit(task, "return_started")
        return True, task.id

    def cancel(self) -> None:
        with self._lock:
            self._cancel_requested = True
            if self.current_task:
                self.current_task.state = RobotState.CANCELLED
                self.current_task.ended_at = time.time()
                task = self.current_task
            else:
                task = None
        if task:
            self._emit(task, "task_cancelled")

    def status(self) -> dict:
        with self._lock:
            task = asdict(self.current_task) if self.current_task else None
            if task:
                task["state"] = task["state"].value
            return {"state": task["state"] if task else RobotState.IDLE.value, "is_busy": bool(task and task["state"] not in {RobotState.IDLE.value, RobotState.ERROR.value, RobotState.CANCELLED.value}), "task": task, "last_response": self.last_response}

    def _set_state(self, task: RobotTask, state: RobotState, error: str | None = None) -> None:
        with self._lock:
            task.state = state
            task.error = error
            if state in {RobotState.IDLE, RobotState.ERROR, RobotState.CANCELLED}:
                task.ended_at = time.time()
        self._emit(task, "state_changed")

    def _emit(self, task: RobotTask, event: str) -> None:
        if not self.event_callback:
            return
        try:
            self.event_callback(task, event)
        except Exception:
            # Auditing must not interrupt a physical navigation task.
            pass

    def _wait_for(self, expected: str, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                if self._cancel_requested:
                    return False
            message = self.transport.read()
            if message:
                self.last_response = message
            if message == expected:
                return True
            time.sleep(0.15)
        return False

    def _run_task(self, task: RobotTask) -> None:
        try:
            self.transport.send(MOVE)
            if not self._wait_for(ARRIVED, self.outbound_timeout):
                state = RobotState.CANCELLED if self._cancel_requested else RobotState.ERROR
                self._set_state(task, state, "Outbound cancelled or timed out")
                return
            self._set_state(task, RobotState.ARRIVED)
            self._set_state(task, RobotState.SPEAKING)
            self.speak(task.description, task.language)
            if not self.auto_return:
                self._set_state(task, RobotState.ARRIVED)
                return
            with self._lock:
                cancelled = self._cancel_requested
            if cancelled:
                self._set_state(task, RobotState.CANCELLED)
                return
            self._set_state(task, RobotState.RETURNING)
            self.transport.send(RETURN_HOME)
            if not self._wait_for(HOME_REACHED, self.return_timeout):
                state = RobotState.CANCELLED if self._cancel_requested else RobotState.ERROR
                self._set_state(task, state, "Return cancelled or timed out")
                return
            self._set_state(task, RobotState.IDLE)
        except Exception as exc:
            self._set_state(task, RobotState.ERROR, str(exc))

    def _run_return(self, task: RobotTask) -> None:
        try:
            self.transport.send(RETURN_HOME)
            if not self._wait_for(HOME_REACHED, self.return_timeout):
                state = RobotState.CANCELLED if self._cancel_requested else RobotState.ERROR
                self._set_state(task, state, "Return cancelled or timed out")
                return
            self._set_state(task, RobotState.IDLE)
        except Exception as exc:
            self._set_state(task, RobotState.ERROR, str(exc))
