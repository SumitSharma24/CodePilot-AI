"""Centralized LLM provider service with structured outputs and graceful fallback."""

import json
import logging
import re
from typing import Optional, Type, TypeVar

from pydantic import BaseModel

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*\}|\[.*\])\s*```", re.DOTALL)


class LLMService:
    """Manages configurable LLM calls (OpenAI or compatible endpoints) with safe error handling."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.has_llm_credentials

    def _build_chat_model(self):
        """Instantiate LangChain ChatOpenAI client from environment configuration."""
        from langchain_openai import ChatOpenAI

        kwargs = {
            "model": self.settings.LLM_MODEL,
            "api_key": self.settings.LLM_API_KEY,
            "temperature": 0.1,
            "timeout": self.settings.LLM_TIMEOUT_SECONDS,
            "max_retries": self.settings.LLM_MAX_RETRIES,
        }
        if self.settings.LLM_BASE_URL.strip():
            kwargs["base_url"] = self.settings.LLM_BASE_URL.strip()
        return ChatOpenAI(**kwargs)

    @staticmethod
    def _extract_json_payload(raw_text: str) -> str:
        match = _JSON_BLOCK_RE.search(raw_text)
        if match:
            return match.group(1)
        start = raw_text.find("{")
        end = raw_text.rfind("}")
        if start != -1 and end > start:
            return raw_text[start : end + 1]
        return raw_text.strip()

    def invoke_structured(
        self,
        schema: Type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> tuple[Optional[T], str]:
        """Invoke the LLM and validate output against a Pydantic schema.

        Tries native structured output first, then function_calling, then JSON-mode fallback
        for broad compatibility across OpenAI and OpenAI-compatible providers.
        """
        if not self.is_configured:
            return None, "LLM credentials not configured; using deterministic local static analysis fallback."

        try:
            from langchain_core.messages import HumanMessage, SystemMessage

            llm = self._build_chat_model()
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]

            # 1. Primary structured output (json_schema / default)
            for method_kwargs in ({}, {"method": "function_calling"}):
                try:
                    structured_llm = llm.with_structured_output(schema, **method_kwargs)
                    result = structured_llm.invoke(messages)
                    if isinstance(result, schema):
                        return result, f"AI Analysis Active ({self.settings.LLM_PROVIDER}/{self.settings.LLM_MODEL})."
                    if isinstance(result, dict):
                        return (
                            schema.model_validate(result),
                            f"AI Analysis Active ({self.settings.LLM_PROVIDER}/{self.settings.LLM_MODEL}).",
                        )
                except Exception:
                    continue

            # 2. Direct JSON text fallback for OpenAI-compatible servers without tool/schema mode
            schema_json = json.dumps(schema.model_json_schema(), indent=2)
            json_messages = [
                SystemMessage(
                    content=(
                        f"{system_prompt}\n\nRespond ONLY with valid JSON matching this schema:\n{schema_json}"
                    )
                ),
                HumanMessage(content=user_prompt),
            ]
            raw_response = llm.invoke(json_messages)
            content = getattr(raw_response, "content", "")
            if isinstance(content, str) and content.strip():
                extracted = self._extract_json_payload(content)
                validated = schema.model_validate_json(extracted)
                return validated, f"AI Analysis Active ({self.settings.LLM_PROVIDER}/{self.settings.LLM_MODEL})."

            return None, "LLM returned an unparseable response; fell back to static AST analysis."
        except Exception as exc:
            err_name = type(exc).__name__
            logger.warning("LLM invocation failed (%s); falling back to local logic.", err_name)
            return None, f"LLM call unavailable ({err_name}); switched gracefully to static AST fallback."
