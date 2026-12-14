"""AdVisor Backend — Decoupled Async OpenAI-Compatible LLM Gateway Client.

Provides infrastructure readiness for communicating with an external
OpenAI-compatible API gateway (e.g., OmniRoute, Groq, or Gemini proxy).
Strictly isolated from ml_engine/ deterministic scoring logic (Principle P1).
"""

from typing import Any, Dict, List, Optional
import httpx

from backend.app.core.config import settings
from backend.app.core.errors import AdVisorException
from backend.app.core.logging import logger


class LLMClientError(AdVisorException):
    """Structured error raised when an LLM gateway request fails."""

    def __init__(
        self,
        message: str,
        code: str = "LLM_CLIENT_ERROR",
        status_code: int = 502,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            message=message,
            code=code,
            status_code=status_code,
            details=details,
        )


class OpenAICompatibleLLMClient:
    """Async client for any OpenAI-compatible `/v1` HTTP gateway."""

    def __init__(
        self,
        enabled: Optional[bool] = None,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self._enabled = enabled
        self._base_url = base_url
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    @property
    def enabled(self) -> bool:
        return settings.LLM_ENABLED if self._enabled is None else self._enabled

    @property
    def base_url(self) -> str:
        raw = settings.LLM_BASE_URL if self._base_url is None else self._base_url
        return (raw or "").strip()

    @property
    def api_key(self) -> str:
        raw = settings.LLM_API_KEY if self._api_key is None else self._api_key
        return (raw or "").strip()

    @property
    def model(self) -> str:
        raw = settings.LLM_MODEL if self._model is None else self._model
        return (raw or "auto").strip()

    @property
    def timeout_seconds(self) -> float:
        raw = settings.LLM_TIMEOUT_SECONDS if self._timeout_seconds is None else self._timeout_seconds
        return float(raw)

    def is_configured(self) -> bool:
        """Returns True when LLM gateway integration is enabled and base URL is set."""
        return bool(self.enabled and self.base_url)

    def _build_headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _create_http_client(self, timeout: float) -> httpx.AsyncClient:
        client_kwargs: Dict[str, Any] = {"timeout": timeout}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport
        return httpx.AsyncClient(**client_kwargs)

    async def chat_completion(
        self,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        temperature: float = 0.4,
        response_format: Optional[Dict[str, Any]] = None,
        max_tokens: Optional[int] = None,
        reasoning_effort: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Calls `POST {LLM_BASE_URL}/chat/completions` and parses the OpenAI payload."""
        if not self.is_configured():
            raise LLMClientError(
                "LLM gateway is disabled or LLM_BASE_URL is not configured.",
                code="LLM_NOT_CONFIGURED",
                status_code=503,
            )

        if not messages:
            raise LLMClientError(
                "messages must be a non-empty list.",
                code="LLM_INVALID_REQUEST",
                status_code=400,
            )

        target_model = (model or self.model).strip() or "auto"
        endpoint = f"{self.base_url.rstrip('/')}/chat/completions"

        payload: Dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format is not None:
            payload["response_format"] = response_format
        if max_tokens is not None:
            payload["max_tokens"] = int(max_tokens)
        if reasoning_effort is not None:
            payload["reasoning_effort"] = reasoning_effort

        try:
            async with self._create_http_client(timeout=self.timeout_seconds) as client:
                response = await client.post(
                    endpoint,
                    json=payload,
                    headers=self._build_headers(),
                )
        except httpx.TimeoutException as exc:
            logger.warning(f"LLM gateway timeout calling {endpoint}: {exc}")
            raise LLMClientError(
                f"LLM gateway request timed out after {self.timeout_seconds}s.",
                code="LLM_TIMEOUT",
                status_code=504,
                details={"endpoint": endpoint, "timeout_seconds": self.timeout_seconds},
            ) from exc
        except httpx.RequestError as exc:
            logger.warning(f"LLM gateway connection error calling {endpoint}: {exc}")
            raise LLMClientError(
                f"Failed to connect to LLM gateway: {exc}",
                code="LLM_CONNECTION_ERROR",
                status_code=502,
                details={"endpoint": endpoint},
            ) from exc
        except Exception as exc:
            logger.error(f"Unexpected error calling LLM gateway {endpoint}: {exc}")
            raise LLMClientError(
                f"Unexpected error communicating with LLM gateway: {exc}",
                code="LLM_UNEXPECTED_ERROR",
                status_code=502,
                details={"endpoint": endpoint},
            ) from exc

        if response.status_code >= 400:
            body_preview = response.text[:500]
            logger.warning(
                f"LLM gateway HTTP {response.status_code} from {endpoint}: {body_preview}"
            )
            raise LLMClientError(
                f"LLM gateway returned HTTP {response.status_code}.",
                code="LLM_HTTP_ERROR",
                status_code=response.status_code,
                details={
                    "endpoint": endpoint,
                    "upstream_status": response.status_code,
                    "body": body_preview,
                },
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMClientError(
                "LLM gateway returned invalid JSON.",
                code="LLM_INVALID_JSON",
                status_code=502,
                details={"body": response.text[:500]},
            ) from exc

        if not isinstance(data, dict):
            raise LLMClientError(
                "LLM gateway response must be a JSON object.",
                code="LLM_INVALID_RESPONSE",
                status_code=502,
            )

        choices = data.get("choices")
        if not isinstance(choices, list) or len(choices) == 0:
            raise LLMClientError(
                "LLM gateway response missing non-empty 'choices' array.",
                code="LLM_INVALID_RESPONSE",
                status_code=502,
                details={"response_keys": list(data.keys())},
            )

        first_choice = choices[0] if isinstance(choices[0], dict) else {}
        message = first_choice.get("message")
        if not isinstance(message, dict) or "content" not in message:
            raise LLMClientError(
                "LLM gateway response choice missing 'message.content'.",
                code="LLM_INVALID_RESPONSE",
                status_code=502,
            )

        return {
            "id": data.get("id"),
            "model": data.get("model", target_model),
            "content": message.get("content"),
            "finish_reason": first_choice.get("finish_reason"),
            "usage": data.get("usage") or {},
            "choices": choices,
        }

    async def check_connection(self) -> Dict[str, Any]:
        """Lightweight connectivity probe against `GET {LLM_BASE_URL}/models`."""
        base_url = self.base_url
        model = self.model

        if not self.is_configured():
            return {
                "configured": False,
                "reachable": False,
                "base_url": base_url,
                "model": model,
                "error": None,
            }

        probe_url = f"{base_url.rstrip('/')}/models"
        probe_timeout = min(self.timeout_seconds, 5.0)

        try:
            async with self._create_http_client(timeout=probe_timeout) as client:
                response = await client.get(probe_url, headers=self._build_headers())
        except httpx.TimeoutException:
            return {
                "configured": True,
                "reachable": False,
                "base_url": base_url,
                "model": model,
                "error": f"LLM gateway timed out after {probe_timeout}s probing /models.",
            }
        except httpx.RequestError as exc:
            return {
                "configured": True,
                "reachable": False,
                "base_url": base_url,
                "model": model,
                "error": f"Unable to reach LLM gateway: {exc}",
            }
        except Exception as exc:
            return {
                "configured": True,
                "reachable": False,
                "base_url": base_url,
                "model": model,
                "error": f"Unexpected probe error: {exc}",
            }

        if 200 <= response.status_code < 300:
            return {
                "configured": True,
                "reachable": True,
                "base_url": base_url,
                "model": model,
                "error": None,
            }

        return {
            "configured": True,
            "reachable": False,
            "base_url": base_url,
            "model": model,
            "error": f"LLM gateway returned HTTP {response.status_code} on /models.",
        }


LLMClient = OpenAICompatibleLLMClient


def get_llm_client() -> OpenAICompatibleLLMClient:
    """FastAPI dependency returning an OpenAI-compatible LLM gateway client."""
    return OpenAICompatibleLLMClient()
