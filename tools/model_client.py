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
