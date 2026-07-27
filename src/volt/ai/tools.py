"""Strictly validated tool requests proposed by an AI model."""

from __future__ import annotations

from dataclasses import dataclass
import json


ALLOWED_TOOLS = {'move_robot', 'return_robot', 'stop_robot', 'get_locations', 'get_announcements'}


@dataclass(frozen=True)
class ToolRequest:
    name: str
    arguments: dict
    message: str


def parse_tool_request(value: str) -> ToolRequest | None:
    """Parse a model response without ever executing it."""
    try:
        payload = json.loads(value.strip().removeprefix('```json').removesuffix('```').strip())
    except (json.JSONDecodeError, AttributeError):
        return None
    name = payload.get('tool')
    arguments = payload.get('arguments', {})
    message = payload.get('message', '')
    if name not in ALLOWED_TOOLS or not isinstance(arguments, dict) or not isinstance(message, str):
        return None
    if name == 'move_robot' and not isinstance(arguments.get('location_id'), int):
        return None
    return ToolRequest(name, arguments, message)
