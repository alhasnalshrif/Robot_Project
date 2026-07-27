"""Minimal client for OpenAI-compatible Qwen endpoints or local Ollama gateways."""

from __future__ import annotations

import json
from urllib.error import URLError
from urllib.request import Request, urlopen


class QwenClient:
    def __init__(self, base_url: str = '', api_key: str = '', model: str = '', timeout: float = 20):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.model)

    def complete(self, system_prompt: str, user_message: str) -> str | None:
        if not self.configured:
            return None
        payload = json.dumps({
            'model': self.model,
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_message},
            ],
            'temperature': 0.2,
        }).encode('utf-8')
        headers = {'Content-Type': 'application/json'}
        if self.api_key:
            headers['Authorization'] = f'Bearer {self.api_key}'
        request = Request(f'{self.base_url}/chat/completions', data=payload, headers=headers, method='POST')
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode('utf-8'))
            return body['choices'][0]['message']['content'].strip()
        except (URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError):
            return None
