from volt.core.events import EventBus


def test_event_bus_delivers_named_and_wildcard_events_and_keeps_history():
    bus = EventBus(history_size=2)
    received = []
    bus.subscribe('robot.state_changed', lambda event: received.append(('named', event.payload['state'])))
    bus.subscribe('*', lambda event: received.append(('all', event.name)))
    bus.subscribe('robot.state_changed', lambda event: (_ for _ in ()).throw(RuntimeError('ignored listener failure')))

    bus.publish('robot.state_changed', state='arrived')
    bus.publish('voice.state_changed', state='speaking')

    assert received == [('named', 'arrived'), ('all', 'robot.state_changed'), ('all', 'voice.state_changed')]
    assert [event['name'] for event in bus.recent()] == ['voice.state_changed', 'robot.state_changed']
