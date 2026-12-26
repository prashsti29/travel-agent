import pytest
from pydantic import BaseModel, Field

from src.llm import LLMHarness, LLMHarnessError


class SimpleResponse(BaseModel):
    name: str = Field(min_length=1)


class FixedProvider:
    def __init__(self, text="ok", structured=None, error=None) -> None:
        self.text = text
        self.structured = structured
        self.error = error

    def generate(self, prompt: str) -> str:
        if self.error:
            raise self.error
        return self.text

    def generate_structured(self, prompt: str, schema: type) -> object:
        if self.error:
            raise self.error
        return self.structured


def test_harness_generates_text():
    result = LLMHarness(FixedProvider(text="hello")).generate_text("Say hello")

    assert result == "hello"


def test_harness_validates_structured_dict():
    result = LLMHarness(FixedProvider(structured={"name": "Goa"})).generate_structured(
        "Return a place",
        SimpleResponse,
    )

    assert result.value.name == "Goa"
    assert result.duration_ms >= 0


def test_harness_rejects_invalid_structured_response():
    harness = LLMHarness(FixedProvider(structured={"name": ""}))

    with pytest.raises(LLMHarnessError, match="validation"):
        harness.generate_structured("Return a place", SimpleResponse)


def test_harness_wraps_provider_text_errors():
    harness = LLMHarness(FixedProvider(error=TimeoutError("slow provider")))

    with pytest.raises(LLMHarnessError, match="TimeoutError"):
        harness.generate_text("Hello")
