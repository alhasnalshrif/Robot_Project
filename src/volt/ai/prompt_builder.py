"""Builds optional LLM prompts from the live local context."""

from __future__ import annotations


class PromptBuilder:
    def build(self, base_prompt: str, *, robot_state: dict, user_role: str | None,
              history: str, tools: list[dict], knowledge: list[dict]) -> str:
        tool_lines = '\n'.join(f"- {tool['name']}: {tool['description']}" for tool in tools) or '- none'
        knowledge_lines = '\n'.join(f"- {item['source']}: {item['text']}" for item in knowledge) or '- no local documents matched'
        return (
            f'{base_prompt}\n\nLive robot state: {robot_state.get("state", "idle")}\n'
            f'User role: {user_role or "guest"}\nAvailable tools:\n{tool_lines}\n'
            f'Conversation memory:\n{history}\nCampus knowledge excerpts:\n{knowledge_lines}\n'
            'Use tools only when necessary. Movement must use a registered tool with valid arguments.'
        )
