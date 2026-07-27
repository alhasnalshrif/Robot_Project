import pytest

from volt.ai.tool_registry import Tool, ToolRegistry


def test_tool_registry_executes_registered_tool_and_describes_it():
    registry = ToolRegistry()
    registry.register(Tool('echo', 'Echo a message', {'message': 'string'}, lambda args: {'ok': True, 'message': args['message']}))
    assert registry.execute('echo', {'message': 'ready'}) == {'ok': True, 'message': 'ready'}
    assert registry.describe()[0]['name'] == 'echo'
    assert registry.execute('missing')['ok'] is False


def test_tool_registry_rejects_duplicates_and_contains_handler_errors():
    registry = ToolRegistry()
    tool = Tool('broken', 'Broken tool', {}, lambda args: (_ for _ in ()).throw(ValueError('bad input')))
    registry.register(tool)
    with pytest.raises(ValueError):
        registry.register(tool)
    assert registry.execute('broken')['message'] == 'bad input'
