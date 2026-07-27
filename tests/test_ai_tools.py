from volt.ai.language import detect_language
from volt.ai.tools import parse_tool_request


def test_detects_arabic_and_parses_a_valid_move_request():
    assert detect_language('فين معمل الاتصالات؟') == 'ar'
    request = parse_tool_request('{"tool":"move_robot","arguments":{"location_id":2},"message":"سأتحرك للمعمل."}')
    assert request.name == 'move_robot'
    assert request.arguments['location_id'] == 2


def test_rejects_unknown_or_invalid_tool_requests():
    assert parse_tool_request('{"tool":"run_shell","arguments":{},"message":"no"}') is None
    assert parse_tool_request('{"tool":"move_robot","arguments":{"location_id":"2"},"message":"no"}') is None
