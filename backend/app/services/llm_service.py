"""Single integration point for the LLM provider (Groq).

If the provider ever changes, only this module needs to be replaced. The rest of
the app depends on `customize_resume()` returning a validated `CustomizeResponse`.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    Groq,
    InternalServerError,
    RateLimitError,
)
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.schemas import ALL_SECTIONS, CustomizeResponse, SectionName
from app.services.prompts import SYSTEM_PROMPT, build_repair_prompt, build_user_prompt

logger = logging.getLogger(__name__)

Message = dict[str, str]


class LLMServiceError(Exception):
    """An LLM failure with a safe, user-facing message and HTTP status."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def truncate_text(text: str, limit: int) -> tuple[str, bool]:
    """Cap text at a word boundary and report whether it was shortened."""
    clean = text.strip()
    if len(clean) <= limit:
        return clean, False

    cut = clean[:limit]
    boundary = max(cut.rfind("\n"), cut.rfind(". "), cut.rfind(" "))
    if boundary > limit * 0.8:
        cut = cut[:boundary]
    return cut.rstrip(), True


def extract_json_object(raw: str) -> dict[str, Any]:
    """Parse a JSON object, tolerating code fences and leading/trailing prose."""
    text = raw.strip().lstrip("\ufeff")
    if not text:
        raise ValueError("The model returned an empty response.")

    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()

    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("No JSON object found in the response.") from None
        payload = json.loads(text[start : end + 1])

    if not isinstance(payload, dict):
        raise ValueError("The response JSON is not an object.")
    return payload


def _create_client(settings: Settings) -> Groq:
    if not settings.groq_api_key.strip():
        raise LLMServiceError(
            503,
            "The AI service isn't configured yet. Add GROQ_API_KEY to the backend environment "
            "and try again.",
        )
    return Groq(api_key=settings.groq_api_key, timeout=settings.llm_timeout_seconds)


def _request_completion(
    client: Groq,
    messages: list[Message],
    settings: Settings,
    *,
    temperature: float | None = None,
) -> str:
    """Make one chat completion call and return the raw text content."""
    response = client.chat.completions.create(
        model=settings.groq_model,
        messages=messages,
        temperature=settings.llm_temperature if temperature is None else temperature,
        max_tokens=settings.llm_max_tokens,
        response_format={"type": "json_object"},
    )
    if not response.choices:
        raise ValueError("The model returned no choices.")
    content = response.choices[0].message.content or ""
    if not content.strip():
        raise ValueError("The model returned an empty response.")
    return content


def _validation_message(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        details = []
        for error in exc.errors()[:4]:
            location = ".".join(str(part) for part in error.get("loc", ()))
            details.append(f"{location}: {error.get('msg', 'invalid value')}")
        return "The JSON did not match the schema. " + "; ".join(details)
    return f"The response was not valid JSON: {exc}"


def _map_provider_error(exc: Exception) -> LLMServiceError:
    """Translate SDK exceptions into safe HTTP errors. Never expose raw details."""
    logger.warning("Groq request failed: %s", type(exc).__name__)

    if isinstance(exc, RateLimitError):
        return LLMServiceError(
            429, "The AI service is busy right now. Please wait a moment and try again."
        )
    if isinstance(exc, AuthenticationError):
        return LLMServiceError(
            503, "The AI service is unavailable because of a configuration issue. Please try again later."
        )
    if isinstance(exc, APITimeoutError):
        return LLMServiceError(504, "The AI took too long to respond. Please try again.")
    if isinstance(exc, APIConnectionError):
        return LLMServiceError(
            502, "We couldn't reach the AI service. Please check your connection and try again."
        )
    if isinstance(exc, BadRequestError):
        return LLMServiceError(
            502, "The AI service rejected the request. Please shorten the inputs and try again."
        )
    if isinstance(exc, (InternalServerError, APIStatusError)):
        return LLMServiceError(502, "The AI service had a temporary problem. Please try again.")
    return LLMServiceError(502, "The AI service returned an unexpected response. Please try again.")


def _normalize_sections(sections: list[SectionName]) -> list[SectionName]:
    """Keep a canonical order and drop duplicates."""
    return [section for section in ALL_SECTIONS if section in sections]


def customize_resume(
    job_description: str,
    resume_text: str,
    sections: list[SectionName],
    *,
    settings: Settings | None = None,
    client: Groq | None = None,
) -> CustomizeResponse:
    """Call the LLM, validate the output and retry once if it is malformed."""
    settings = settings or get_settings()
    selected = _normalize_sections(sections)
    if not selected:
        raise LLMServiceError(400, "Select at least one section to customize.")

    jd_text, jd_truncated = truncate_text(job_description, settings.max_jd_chars)
    source_text, resume_truncated = truncate_text(resume_text, settings.max_resume_chars)

    warnings: list[str] = []
    if jd_truncated:
        warnings.append(
            f"Your job description was long, so only the first {settings.max_jd_chars:,} "
            "characters were analyzed."
        )
    if resume_truncated:
        warnings.append(
            f"Your resume was long, so only the first {settings.max_resume_chars:,} "
            "characters were analyzed."
        )

    messages: list[Message] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": build_user_prompt(
                jd_text,
                source_text,
                selected,
                jd_truncated=jd_truncated,
                resume_truncated=resume_truncated,
            ),
        },
    ]

    provider = client or _create_client(settings)

    try:
        raw = _request_completion(provider, messages, settings)
        try:
            payload = extract_json_object(raw)
            result = CustomizeResponse.model_validate(payload)
        except (ValueError, ValidationError) as first_error:
            repair_messages = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": build_repair_prompt(raw, _validation_message(first_error))},
            ]
            repaired = _request_completion(provider, repair_messages, settings, temperature=0.1)
            try:
                payload = extract_json_object(repaired)
                result = CustomizeResponse.model_validate(payload)
            except (ValueError, ValidationError):
                raise LLMServiceError(
                    502,
                    "The AI returned a response we couldn't read. Please try again.",
                ) from None
    except LLMServiceError:
        raise
    except Exception as exc:
        raise _map_provider_error(exc) from exc

    result.sections = selected
    result.truncated = jd_truncated or resume_truncated
    result.warnings = warnings
    return result
