import time

from volt.robot.manager import RobotManager, RobotState


class SimulatedTransport:
    def __init__(self):
        self.sent = []

    def send(self, command):
        self.sent.append(command)

    def read(self):
        if self.sent == ["1"]:
            return "2"
        if self.sent and self.sent[-1] == "3":
            return "0"
        return None


def test_robot_manager_runs_one_complete_simulated_task():
    spoken = []
    transport = SimulatedTransport()
    manager = RobotManager(transport, lambda text, lang: spoken.append((text, lang)), 1, 1)
    started, _ = manager.start_move(1, "Lab 101", "admin")
    assert started
    manager.current_thread.join(timeout=2)
    assert transport.sent == ["1", "3"]
    assert spoken == [("Lab 101", "en")]
    assert manager.status()["state"] == RobotState.IDLE.value


def test_robot_manager_emits_state_events():
    events = []
    transport = SimulatedTransport()
    manager = RobotManager(
        transport,
        lambda text, lang: None,
        1,
        1,
        event_callback=lambda task, event: events.append((event, task.state.value)),
    )
    manager.start_move(7, "Lab 7")
    manager.current_thread.join(timeout=2)
    assert ("task_started", "outbound") in events
    assert ("state_changed", "returning") in events
    assert events[-1] == ("state_changed", "idle")


def test_robot_manager_can_return_home_without_outbound_task():
    transport = SimulatedTransport()
    manager = RobotManager(transport, lambda text, lang: None, 1, 1)
    started, _ = manager.start_return('local')
    assert started
    manager.current_thread.join(timeout=2)
    assert transport.sent == ['3']
    assert manager.status()['state'] == RobotState.IDLE.value
