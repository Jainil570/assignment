"""Replaceable LLM providers. The harness depends only on the `LLMProvider` protocol."""

import logging
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from app.core.config import Settings
from app.harness.decision import Evaluation
from app.knowledge.models import RetrievedChunk
from app.llm import prompts

log = logging.getLogger("recon.llm")


class LLMError(RuntimeError):
    """Raised when the provider cannot produce a usable result. Callers must fail safe."""


class Classification(BaseModel):
    decision: Literal["ALLOW", "WARN"]
    policy_ids: list[str] = Field(default_factory=list)
    rationale: str


class LLMProvider(Protocol):
    name: str
    model: str | None

    def classify(self, message: str, retrieved: list[RetrievedChunk]) -> Classification: ...

    def respond(self, system: str, prompt: str) -> str: ...


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str):
        import anthropic

        self._anthropic = anthropic
        self.client = anthropic.Anthropic(api_key=api_key, timeout=60.0, max_retries=2)
        self.model = model

    def classify(self, message: str, retrieved: list[RetrievedChunk]) -> Classification:
        try:
            resp = self.client.messages.parse(
                model=self.model,
                max_tokens=2000,
                output_config={"effort": "low"},
                system=prompts.CLASSIFIER_SYSTEM,
                messages=[{"role": "user", "content": prompts.classifier_prompt(message, retrieved)}],
                output_format=Classification,
            )
        except self._anthropic.APIError as exc:
            raise LLMError(f"classifier request failed: {type(exc).__name__}") from exc
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            raise LLMError(f"classifier returned no usable output (stop_reason={resp.stop_reason})")
        return resp.parsed_output

    def respond(self, system: str, prompt: str) -> str:
        try:
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=4000,
                output_config={"effort": "low"},
                system=system,
                messages=[{"role": "user", "content": prompt}],
            )
        except self._anthropic.APIError as exc:
            raise LLMError(f"response request failed: {type(exc).__name__}") from exc
        if resp.stop_reason == "refusal":
            raise LLMError("model declined to respond")
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        if not text:
            raise LLMError("empty response")
        return text


class MockProvider:
    """Offline provider for local demos and tests. Clearly labelled as mock in every result.

    It performs no model reasoning: `respond` raises so the harness uses its deterministic,
    policy-grounded fallback response, and `classify` returns ALLOW with an explicit mock rationale.
    """

    name = "mock"
    model = None

    def classify(self, message: str, retrieved: list[RetrievedChunk]) -> Classification:
        return Classification(
            decision="ALLOW", policy_ids=[],
            rationale="Mock mode: no LLM classification performed; deterministic rules found no violation.",
        )

    def respond(self, system: str, prompt: str) -> str:
        raise LLMError("mock mode: no LLM configured")


def build_provider(settings: Settings) -> LLMProvider:
    choice = settings.recon_llm_provider.lower()
    if choice == "mock":
        return MockProvider()
    if settings.anthropic_api_key:
        return AnthropicProvider(settings.anthropic_api_key, settings.recon_model)
    if choice == "anthropic":
        log.warning("RECON_LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set; using mock provider")
    return MockProvider()


def is_mock(provider: LLMProvider) -> bool:
    return provider.name == "mock"


__all__ = ["AnthropicProvider", "Classification", "Evaluation", "LLMError", "LLMProvider", "MockProvider",
           "build_provider", "is_mock"]
