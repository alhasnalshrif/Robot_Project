"""Explicit, testable registry for every capability VOLT may execute."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], dict[str, Any]]


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f'Duplicate tool: {tool.name}')
        self._tools[tool.name] = tool

    def execute(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        tool = self._tools.get(name)
        if not tool:
            return {'ok': False, 'message': f'Unknown tool: {name}'}
        try:
            return tool.handler(arguments or {})
        except Exception as error:
            return {'ok': False, 'message': str(error)}

    def describe(self) -> list[dict[str, Any]]:
        return [{'name': tool.name, 'description': tool.description, 'schema': tool.schema} for tool in self._tools.values()]
