from collections.abc import Callable, Mapping, Sequence
from typing import Any, TypeVar

import httpx
import ollama
from pydantic import BaseModel, ValidationError


ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class ModelClientError(Exception):
    """Base exception for shared model client failures."""


class ModelConnectionError(ModelClientError):
    """Raised when the Ollama service cannot be reached."""


class ModelInferenceError(ModelClientError):
    """Raised when Ollama rejects or fails an inference request."""


class MalformedModelOutputError(ModelClientError):
    """Raised when model output is not valid for the requested schema."""


class GemmaClient:
    def __init__(
        self,
        model: str = "gemma4:12b",
        chat_fn: Callable[..., Any] | None = None,
        timeout_seconds: float = 120,
    ) -> None:
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._chat_fn = (
            chat_fn
            if chat_fn is not None
            else ollama.Client(timeout=timeout_seconds).chat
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

        try:
            response = self._chat_fn(
                model=self.model,
                messages=[message],
                format=response_model.model_json_schema(),
                think=False,
                options=options,
            )
        except (
            ollama.RequestError,
            httpx.RequestError,
            ConnectionError,
            TimeoutError,
        ) as error:
            raise ModelConnectionError(
                f"Could not connect to Ollama for model '{self.model}'."
            ) from error
        except ollama.ResponseError as error:
            raise ModelInferenceError(
                f"Ollama rejected inference for model '{self.model}'."
            ) from error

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
