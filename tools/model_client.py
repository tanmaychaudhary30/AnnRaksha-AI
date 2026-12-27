from contextlib import nullcontext
import logging
import math
import os
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypeVar

import httpx
import ollama
from pydantic import BaseModel, ValidationError


ResponseModel = TypeVar("ResponseModel", bound=BaseModel)
DEFAULT_TIMEOUT_SECONDS = 300.0
TIMEOUT_ENV = "ANNRAKSHA_MODEL_TIMEOUT_SECONDS"
KEEP_ALIVE_ENV = "ANNRAKSHA_MODEL_KEEP_ALIVE"
logger = logging.getLogger(__name__)


class ModelClientError(Exception):
    """Base exception for shared model client failures."""


class ModelConnectionError(ModelClientError):
    """Raised when the Ollama service cannot be reached."""


class ModelTimeoutError(ModelClientError):
    """Raised when an inference request exceeds the HTTP timeout."""


class ModelConfigurationError(ModelClientError):
    """Raised when model client configuration is invalid."""


class ModelInferenceError(ModelClientError):
    """Raised when Ollama rejects or fails an inference request."""


class MalformedModelOutputError(ModelClientError):
    """Raised when model output is not valid for the requested schema."""


def _resolve_timeout(timeout_seconds: float | None) -> float:
    value = (
        os.getenv(TIMEOUT_ENV, str(DEFAULT_TIMEOUT_SECONDS))
        if timeout_seconds is None
        else timeout_seconds
    )
    try:
        timeout = float(value)
    except (TypeError, ValueError) as error:
        raise ModelConfigurationError(
            f"{TIMEOUT_ENV} must be a positive number of seconds."
        ) from error
    if not math.isfinite(timeout) or timeout <= 0:
        raise ModelConfigurationError(
            f"{TIMEOUT_ENV} must be a positive, finite number of seconds."
        )
    return timeout


def _response_metrics(response: Any, elapsed: float) -> dict[str, Any]:
    metrics: dict[str, Any] = {"elapsed_seconds": round(elapsed, 3)}
    for name in ("total_duration", "load_duration", "prompt_eval_duration", "eval_duration"):
        value = getattr(response, name, None)
        if isinstance(value, (int, float)):
            metrics[f"{name}_seconds"] = round(value / 1e9, 3)
    for name in ("prompt_eval_count", "eval_count", "done_reason"):
        value = getattr(response, name, None)
        if isinstance(value, (int, str)):
            metrics[name] = value
    return metrics


class GemmaClient:
    def __init__(
        self,
        model: str = "gemma4:12b",
        chat_fn: Callable[..., Any] | None = None,
        timeout_seconds: float | None = None,
        keep_alive: str | None = None,
    ) -> None:
        self.model = model
        self.timeout_seconds = _resolve_timeout(timeout_seconds)
        self.keep_alive = (
            keep_alive if keep_alive is not None
            else os.getenv(KEEP_ALIVE_ENV, "10m")
        )
        self.last_metrics: dict[str, Any] | None = None
        self._chat_fn = (
            chat_fn
            if chat_fn is not None
            else ollama.Client(timeout=self.timeout_seconds).chat
        )

    def generate_structured(
        self,
        prompt: str,
        response_model: type[ResponseModel],
        *,
        options: Mapping[str, Any] | None = None,
        images: Sequence[bytes | str] | None = None,
    ) -> ResponseModel:
        message: dict[str, Any] = {
            "role": "user",
            "content": prompt,
        }
        if images:
            message["images"] = list(images)

        self.last_metrics = None
        started = time.perf_counter()
        try:
            response = self._chat_fn(
                model=self.model,
                messages=[message],
                format=response_model.model_json_schema(),
                think=False,
                options=options,
                keep_alive=self.keep_alive,
            )
        except httpx.ConnectTimeout as error:
            raise ModelConnectionError(
                f"Connection to Ollama timed out for model '{self.model}'."
            ) from error
        except (httpx.TimeoutException, TimeoutError) as error:
            elapsed = time.perf_counter() - started
            logger.warning("Model request timed out: model=%s elapsed_seconds=%.2f timeout_seconds=%s",
                           self.model, elapsed, self.timeout_seconds)
            raise ModelTimeoutError(
                f"Ollama did not complete the request within the configured HTTP "
                f"timeout ({self.timeout_seconds:g} seconds). No successful report was created."
            ) from error
        except (
            ollama.RequestError,
            httpx.RequestError,
            ConnectionError,
        ) as error:
            raise ModelConnectionError(
                f"Could not connect to Ollama for model '{self.model}'."
            ) from error
        except ollama.ResponseError as error:
            raise ModelInferenceError(
                f"Ollama rejected inference for model '{self.model}'."
            ) from error

        self.last_metrics = _response_metrics(response, time.perf_counter() - started)
        logger.info("Ollama response metrics: model=%s %s", self.model, self.last_metrics)

        raw_output = getattr(getattr(response, "message", None), "content", None)
        if not isinstance(raw_output, str):
            raise MalformedModelOutputError(
                "Ollama returned no text content for structured output."
            )

        try:
            return response_model.model_validate_json(raw_output)
        except (ValidationError, TypeError, ValueError) as error:
            raise MalformedModelOutputError(
                "Ollama returned malformed or schema-invalid JSON."
            ) from error


# The local client remains the default. Hosted inference is explicit and is never
# selected automatically after a local failure.
BACKEND_ENV = "ANNRAKSHA_MODEL_BACKEND"
CLOUD_MODEL_ENV = "ANNRAKSHA_GEMINI_MODEL"
CLOUD_KEY_ENV = "GEMINI_API_KEY"
DEFAULT_CLOUD_MODEL = "gemini-3.1-flash-lite"


def model_backend() -> str:
    return os.getenv(BACKEND_ENV, "ollama").strip().lower()


def model_label() -> str:
    return {
        "ollama": "Gemma 4 12B (local Ollama)",
        "gemini": os.getenv(CLOUD_MODEL_ENV, DEFAULT_CLOUD_MODEL) + " (Google-hosted)",
    }.get(model_backend(), "unconfigured model")


def _inline_image(image: bytes | str) -> dict[str, Any]:
    import base64

    if not isinstance(image, bytes):
        raise ModelConfigurationError("Hosted inference requires uploaded image bytes.")
    if image.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif image.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    else:
        raise ModelConfigurationError("Hosted inference accepts JPEG or PNG images.")
    return {"inlineData": {"mimeType": mime, "data": base64.b64encode(image).decode("ascii")}}


class GeminiClient:
    """Explicit Google-hosted structured inference; no retries or fallback."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        post_fn: Callable[..., Any] | None = None,
        request_guard: Callable[..., Any] | None = None,
    ) -> None:
        import re

        self.model = model or os.getenv(CLOUD_MODEL_ENV, DEFAULT_CLOUD_MODEL)
        if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", self.model):
            raise ModelConfigurationError("Configure a valid Gemini model identifier.")
        self._api_key = (api_key if api_key is not None else os.getenv(CLOUD_KEY_ENV, "")).strip()
        if not self._api_key:
            raise ModelConfigurationError("Hosted inference requires a server-side GEMINI_API_KEY.")
        self.timeout_seconds = _resolve_timeout(timeout_seconds)
        self._post_fn = post_fn or httpx.post
        self._request_guard = request_guard
        self.last_metrics: dict[str, Any] | None = None

    def generate_structured(
        self,
        prompt: str,
        response_model: type[ResponseModel],
        *,
        options: Mapping[str, Any] | None = None,
        images: Sequence[bytes | str] | None = None,
        audio: bytes | None = None,
    ) -> ResponseModel:
        self.last_metrics = None
        if options:
            raise ModelConfigurationError("Local Ollama options are not supported by the hosted client.")
        if self._request_guard is not None and (len(prompt) > 40000 or len(images or ()) > 3
                or sum(len(image) for image in images or ()) > 2 * 1024 * 1024):
            raise ModelConfigurationError("Public beta accepts up to three sample photos totaling 2 MiB and bounded text.")
        parts: list[dict[str, Any]] = [{"text": prompt}]
        # Keep inline request size below the provider's request limit, accounting
        # for base64 expansion. Reject rather than silently dropping images.
        if sum(len(image) for image in images or ()) > 12 * 1024 * 1024:
            raise ModelConfigurationError("Hosted image uploads must total at most 12 MiB.")
        parts.extend(_inline_image(image) for image in images or ())
        if audio is not None:
            import base64
            from tools.audio import checked_wav, InvalidRecordingError
            if images:
                raise ModelConfigurationError("Voice transcription must not include images.")
            try:
                validated_audio = checked_wav(audio)
            except InvalidRecordingError as error:
                raise ModelConfigurationError(str(error)) from None
            parts.append({"inlineData": {
                "mimeType": "audio/wav",
                "data": base64.b64encode(validated_audio).decode("ascii"),
            }})
        request = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": response_model.model_json_schema(),
                "maxOutputTokens": 4096,
            },
        }
        started = time.perf_counter()
        try:
            with self._request_guard() if self._request_guard else nullcontext():
                response = self._post_fn(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                    headers={"x-goog-api-key": self._api_key},
                    json=request,
                    timeout=self.timeout_seconds,
                )
        except httpx.ConnectTimeout:
            raise ModelConnectionError("Could not connect to Google-hosted inference.") from None
        except (httpx.TimeoutException, TimeoutError):
            raise ModelTimeoutError("Hosted inference timed out. No successful report was created.") from None
        except (httpx.RequestError, ConnectionError):
            raise ModelConnectionError("Could not connect to Google-hosted inference.") from None

        if response.status_code in (401, 403):
            raise ModelConfigurationError("Hosted inference access denied. Check model availability and account configuration.")
        if response.status_code == 429:
            raise ModelInferenceError("Hosted inference quota exhausted or rate limited. Try later.")
        if response.status_code != 200:
            # Do not display response bodies, headers, prompts or keys.
            raise ModelInferenceError(f"Hosted inference failed (HTTP {response.status_code}).")
        try:
            payload = response.json()
            candidate = payload["candidates"][0]
            finish_reason = candidate.get("finishReason")
            if finish_reason != "STOP":
                raise ModelInferenceError("Hosted inference did not finish normally. No successful report was created.")
            raw = "".join(
                part["text"] for part in candidate["content"]["parts"]
                if isinstance(part.get("text"), str) and not part.get("thought", False)
            )
            result = response_model.model_validate_json(raw)
        except (KeyError, IndexError, TypeError, ValueError, ValidationError, AttributeError):
            raise MalformedModelOutputError("Hosted inference returned no valid schema-compatible report.") from None
        usage = payload.get("usageMetadata") or {}
        self.last_metrics = {
            "elapsed_seconds": round(time.perf_counter() - started, 3),
            "done_reason": finish_reason,
        }
        for source, dest in (("promptTokenCount", "prompt_eval_count"), ("candidatesTokenCount", "eval_count")):
            if isinstance(usage.get(source), int):
                self.last_metrics[dest] = usage[source]
        logger.info("Hosted response metrics: model=%s %s", self.model, self.last_metrics)
        return result


def create_model_client() -> GemmaClient | GeminiClient:
    backend = model_backend()
    from services.public_beta import access_mode, public_beta_enabled
    if access_mode() not in {"restricted", "public_beta"}:
        raise ModelConfigurationError("Invalid access mode.")
    if public_beta_enabled():
        from services.beta_model_guard import create_beta_client
        return create_beta_client()
    if backend == "ollama":
        return GemmaClient()
    if backend == "gemini":
        return GeminiClient()
    raise ModelConfigurationError(f"Set {BACKEND_ENV} to ollama or gemini.")
