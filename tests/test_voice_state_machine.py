from volt.core.state import VoiceState, VoiceStateMachine


def test_voice_state_machine_accepts_valid_pipeline_and_rejects_invalid_jump():
    machine = VoiceStateMachine()
    assert not machine.transition(VoiceState.MOVING)
    for state in (VoiceState.LISTENING, VoiceState.RECOGNIZING, VoiceState.THINKING, VoiceState.MOVING, VoiceState.ARRIVED, VoiceState.SPEAKING, VoiceState.IDLE):
        assert machine.transition(state)
    assert machine.state == VoiceState.IDLE


def test_voice_state_machine_recovers_from_error():
    machine = VoiceStateMachine()
    assert machine.transition(VoiceState.LISTENING)
    assert machine.transition(VoiceState.ERROR)
    machine.reset()
    assert machine.state == VoiceState.IDLE
