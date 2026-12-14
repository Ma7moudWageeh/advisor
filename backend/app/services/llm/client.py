"""AdVisor Backend — Provider-Agnostic LLM Client Interface & Implementation.

Supports structured JSON output, mock handlers for testing, and environment-driven providers.
Reference: docs/04_system_architecture_and_specs.md §1 (client.py), §3.2.
"""

import json
import os
import re
from typing import Any, Callable, Dict, Optional


def extract_json_from_text(text: str) -> Dict[str, Any]:
    """Extracts JSON object from text, handling markdown code fences."""
    text = text.strip()
    # Match ```json ... ``` or ``` ... ```
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        raw_json = match.group(1)
    else:
        # Match outermost curly braces
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            raw_json = text[start : end + 1]
        else:
            raw_json = text

    return json.loads(raw_json)


class LLMClient:
    """Abstract interface for LLM text and structured JSON generation."""

    def generate(
        self,
        prompt: str,
        system_prompt: str,
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Generates structured JSON response conforming to json_schema."""
        raise NotImplementedError


class DefaultLLMClient(LLMClient):
    """Default LLM client supporting mock injections and live providers."""

    _mock_handler: Optional[Callable[[str, str], Dict[str, Any]]] = None

    @classmethod
    def set_mock_handler(
        cls,
        handler: Optional[Callable[[str, str], Dict[str, Any]]],
    ) -> None:
        """Injects a mock response generator for deterministic testing."""
        cls._mock_handler = staticmethod(handler) if handler else None

    def generate(
        self,
        prompt: str,
        system_prompt: str,
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        # 1. If mock handler is active, invoke it
        if self._mock_handler is not None:
            return self._mock_handler(prompt, system_prompt)

        # 2. Check for OpenAI or other LLM API keys in environment
        api_key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
        if not api_key:
            # Default fallback mock response for offline / dev mode
            raise RuntimeError(
                "LLM_API_KEY is not configured and no mock handler was registered."
            )

        # Live API call would happen here via requests / httpx with response_format={"type": "json_object"}
        # For our architecture, requests can use standard OpenAI-compatible endpoint
        import urllib.request

        endpoint = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1/chat/completions")
        model = os.getenv("LLM_MODEL", "gpt-4o-mini")

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.7,
        }

        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )

        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            return extract_json_from_text(content)
