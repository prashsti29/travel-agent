from time import perf_counter
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from .provider import LLMProvider


T = TypeVar("T", bound=BaseModel)


class LLMHarnessError(RuntimeError):
    """A provider call or structured response failed validation."""


class LLMCallResult(Generic[T]):
    def __init__(self, value: T, duration_ms: float) -> None:
        self.value = value
        self.duration_ms = duration_ms


class LLMHarness:
    """Reusable call boundary for text and Pydantic-structured LLM responses."""

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    def generate_text(self, prompt: str) -> str:
        try:
            response = self.provider.generate(prompt)
        except Exception as exc:
            raise LLMHarnessError(
                f"LLM text generation failed: {type(exc).__name__}: {exc}"
            ) from exc

        if not isinstance(response, str):
            raise LLMHarnessError("LLM text generation returned a non-string response")

        return response

    def generate_structured(self, prompt: str, schema: type[T]) -> LLMCallResult[T]:
        started = perf_counter()
        try:
            response = self.provider.generate_structured(prompt, schema)
        except ValidationError as exc:
            raise LLMHarnessError(
                f"LLM response failed {schema.__name__} validation: {exc}"
            ) from exc
        except Exception as exc:
            raise LLMHarnessError(
                f"LLM structured generation failed: {type(exc).__name__}: {exc}"
            ) from exc

        if isinstance(response, schema):
            validated = response
        elif isinstance(response, dict):
            try:
                validated = schema.model_validate(response)
            except ValidationError as exc:
                raise LLMHarnessError(
                    f"LLM response failed {schema.__name__} validation: {exc}"
                ) from exc
        else:
            raise LLMHarnessError(
                f"LLM structured generation returned {type(response).__name__}; "
                f"expected {schema.__name__}"
            )

        duration_ms = (perf_counter() - started) * 1000
        return LLMCallResult(validated, duration_ms)
