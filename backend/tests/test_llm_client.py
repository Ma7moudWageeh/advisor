"""AdVisor Backend: Unit Tests for Decoupled OpenAI-Compatible LLM Client & Status Endpoint.

Verifies (with mocked httpx transports and zero live network calls):
- Disabled / unconfigured state returns safe status without errors.
- Valid OpenAI-compatible chat completion parsing and request headers/payload.
- Timeout, network, and HTTP 4xx/5xx error wrapping into LLMClientError.
- GET /api/v1/llm/status endpoint behavior across disabled, reachable, and unreachable states.
"""

import asyncio
import json
from typing import Dict

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.services.llm_client import (
    LLMClientError,
    OpenAICompatibleLLMClient,
    get_llm_client,
)


def test_disabled_client_returns_safe_status_without_errors():
    """Disabled or empty-URL clients return safe status and never make network calls."""
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"data": []})

    transport = httpx.MockTransport(handler)
    client = OpenAICompatibleLLMClient(
        enabled=False,
        base_url="http://localhost:20128/v1",
        api_key="",
        model="auto",
        transport=transport,
    )

    assert client.is_configured() is False
    status_res = asyncio.run(client.check_connection())
    assert status_res == {
        "configured": False,
        "reachable": False,
        "base_url": "http://localhost:20128/v1",
        "model": "auto",
        "error": None,
    }
    assert called is False

    # Enabled=True but blank base_url is also treated as unconfigured
    blank_url_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="   ",
        api_key="sk-test",
        transport=transport,
    )
    assert blank_url_client.is_configured() is False
    assert asyncio.run(blank_url_client.check_connection())["configured"] is False

    with pytest.raises(LLMClientError) as exc_info:
        asyncio.run(client.chat_completion(messages=[{"role": "user", "content": "hi"}]))
    assert exc_info.value.code == "LLM_NOT_CONFIGURED"
    assert exc_info.value.status_code == 503


def test_chat_completion_parses_openai_response_and_sends_headers():
    """Validates POST /chat/completions request format, auth header, and response parsing."""
    captured: Dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("Authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-123",
                "model": "omni-gpt-4o-mini",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": '{"hook": "3 steps to save time"}',
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 12, "completion_tokens": 9, "total_tokens": 21},
            },
        )

    client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1/",
        api_key="test-secret-key",
        model="auto",
        timeout_seconds=15.0,
        transport=httpx.MockTransport(handler),
    )

    assert client.is_configured() is True
    result = asyncio.run(
        client.chat_completion(
            messages=[
                {"role": "system", "content": "Be concise."},
                {"role": "user", "content": "Write a hook."},
            ],
            temperature=0.25,
            response_format={"type": "json_object"},
        )
    )

    assert captured["method"] == "POST"
    assert captured["url"] == "http://localhost:20128/v1/chat/completions"
    assert captured["auth"] == "Bearer test-secret-key"
    assert captured["body"] == {
        "model": "auto",
        "messages": [
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": "Write a hook."},
        ],
        "temperature": 0.25,
        "response_format": {"type": "json_object"},
    }

    assert result["id"] == "chatcmpl-123"
    assert result["model"] == "omni-gpt-4o-mini"
    assert result["content"] == '{"hook": "3 steps to save time"}'
    assert result["finish_reason"] == "stop"
    assert result["usage"]["total_tokens"] == 21
    assert len(result["choices"]) == 1


def test_chat_completion_wraps_timeout_and_http_errors():
    """Timeout, network failures, and HTTP 4xx/5xx raise structured LLMClientError."""
    # 1. Timeout handling
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out reading response", request=request)

    timeout_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        api_key="k",
        timeout_seconds=5.0,
        transport=httpx.MockTransport(timeout_handler),
    )
    with pytest.raises(LLMClientError) as timeout_exc:
        asyncio.run(timeout_client.chat_completion(messages=[{"role": "user", "content": "ping"}]))
    assert timeout_exc.value.code == "LLM_TIMEOUT"
    assert timeout_exc.value.status_code == 504

    # 2. HTTP 4xx (e.g., 429 rate limit)
    client_429 = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        api_key="k",
        transport=httpx.MockTransport(
            lambda req: httpx.Response(429, json={"error": "rate limit exceeded"})
        ),
    )
    with pytest.raises(LLMClientError) as exc_429:
        asyncio.run(client_429.chat_completion(messages=[{"role": "user", "content": "ping"}]))
    assert exc_429.value.code == "LLM_HTTP_ERROR"
    assert exc_429.value.status_code == 429

    # 3. HTTP 5xx (e.g., 502 upstream gateway error)
    client_502 = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        api_key="k",
        transport=httpx.MockTransport(
            lambda req: httpx.Response(502, text="Bad Gateway")
        ),
    )
    with pytest.raises(LLMClientError) as exc_502:
        asyncio.run(client_502.chat_completion(messages=[{"role": "user", "content": "ping"}]))
    assert exc_502.value.code == "LLM_HTTP_ERROR"
    assert exc_502.value.status_code == 502

    # 4. Malformed OpenAI response without choices
    malformed_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        api_key="k",
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"choices": []})),
    )
    with pytest.raises(LLMClientError) as exc_bad_shape:
        asyncio.run(malformed_client.chat_completion(messages=[{"role": "user", "content": "ping"}]))
    assert exc_bad_shape.value.code == "LLM_INVALID_RESPONSE"


def test_check_connection_handles_reachable_and_error_states():
    """check_connection probes GET /models and never raises on failures."""
    # Reachable 200 OK
    ok_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        api_key="omni-key",
        model="gemini-2.5-flash",
        transport=httpx.MockTransport(
            lambda req: (
                httpx.Response(200, json={"data": [{"id": "gemini-2.5-flash"}]})
                if req.url.path.endswith("/models")
                else httpx.Response(404)
            )
        ),
    )
    res_ok = asyncio.run(ok_client.check_connection())
    assert res_ok == {
        "configured": True,
        "reachable": True,
        "base_url": "http://localhost:20128/v1",
        "model": "gemini-2.5-flash",
        "error": None,
    }

    # Timeout during probe -> safe dict with reachable=False
    def probe_timeout(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("connect timeout", request=req)

    timeout_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        model="auto",
        transport=httpx.MockTransport(probe_timeout),
    )
    res_timeout = asyncio.run(timeout_client.check_connection())
    assert res_timeout["configured"] is True
    assert res_timeout["reachable"] is False
    assert "timed out" in (res_timeout["error"] or "").lower()

    # HTTP 500 during probe -> safe dict with reachable=False
    err_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        model="auto",
        transport=httpx.MockTransport(lambda req: httpx.Response(500, text="Internal Error")),
    )
    res_err = asyncio.run(err_client.check_connection())
    assert res_err["configured"] is True
    assert res_err["reachable"] is False
    assert "500" in (res_err["error"] or "")


def test_llm_status_endpoint_disabled_default(monkeypatch: pytest.MonkeyPatch):
    """GET /api/v1/llm/status reflects default disabled config safely."""
    monkeypatch.setattr(settings, "LLM_ENABLED", False)
    monkeypatch.setattr(settings, "LLM_BASE_URL", "http://localhost:20128/v1")
    monkeypatch.setattr(settings, "LLM_MODEL", "auto")

    with TestClient(app) as client:
        res = client.get("/api/v1/llm/status")
        assert res.status_code == 200
        assert res.json() == {
            "configured": False,
            "reachable": False,
            "base_url": "http://localhost:20128/v1",
            "model": "auto",
            "error": None,
        }

        health_res = client.get("/api/v1/health")
        assert health_res.status_code == 200
        assert health_res.json()["llm_ready"] is False


def test_llm_status_endpoint_with_mocked_gateway():
    """GET /api/v1/llm/status and /health report live probe state via dependency override."""
    reachable_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        api_key="test-key",
        model="auto",
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"data": []})),
    )
    unreachable_client = OpenAICompatibleLLMClient(
        enabled=True,
        base_url="http://localhost:20128/v1",
        api_key="test-key",
        model="auto",
        transport=httpx.MockTransport(lambda req: httpx.Response(503, text="Unavailable")),
    )

    try:
        app.dependency_overrides[get_llm_client] = lambda: reachable_client
        with TestClient(app) as client:
            res = client.get("/api/v1/llm/status")
            assert res.status_code == 200
            assert res.json() == {
                "configured": True,
                "reachable": True,
                "base_url": "http://localhost:20128/v1",
                "model": "auto",
                "error": None,
            }
            health = client.get("/api/v1/health").json()
            assert health["llm_ready"] is True

        app.dependency_overrides[get_llm_client] = lambda: unreachable_client
        with TestClient(app) as client:
            res_down = client.get("/api/v1/llm/status")
            assert res_down.status_code == 200
            data_down = res_down.json()
            assert data_down["configured"] is True
            assert data_down["reachable"] is False
            assert "503" in (data_down["error"] or "")
    finally:
        app.dependency_overrides.clear()
