"""LLM integration with a single, swappable provider boundary.

Gemini (official ``google-genai`` SDK) is the default. Groq remains supported
as an alternative and can be selected with ``LLM_PROVIDER=groq``. The rest of
the app only depends on ``customize_resume()`` returning a validated response.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, cast

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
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
from app.schemas import ALL_SECTIONS, CustomizeResponse, LLMOutput, SectionName
from app.services.prompts import SYSTEM_PROMPT, build_repair_prompt, build_user_prompt

logger = logging.getLogger(__name__)

Message = dict[str, str]
ProviderClient = Groq | genai.Client
SUPPORTED_PROVIDERS = {"gemini", "groq"}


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


def _validate_provider(settings: Settings) -> str:
    provider = settings.provider
    if provider not in SUPPORTED_PROVIDERS:
        raise LLMServiceError(
            503, "LLM_PROVIDER must be either 'gemini' or 'groq'. Check the backend environment."
        )
    return provider


def _create_client(settings: Settings, provider: str) -> ProviderClient:
    if provider == "gemini":
        if not settings.gemini_api_key.strip():
            raise LLMServiceError(
                503,
                "The AI service isn't configured yet. Add GEMINI_API_KEY to the backend environment.",
            )
        return genai.Client(
            api_key=settings.gemini_api_key,
            http_options=genai_types.HttpOptions(
                api_version=settings.gemini_api_version,
                timeout=int(settings.llm_timeout_seconds * 1000),
                retry_options=genai_types.HttpRetryOptions(
                    attempts=2,
                    initial_delay=0.5,
                    max_delay=4.0,
                ),
            ),
        )

    if not settings.groq_api_key.strip():
        raise LLMServiceError(
            503,
            "The AI service isn't configured yet. Add GROQ_API_KEY to the backend environment.",
        )
    return Groq(api_key=settings.groq_api_key, timeout=settings.llm_timeout_seconds)


def _gemini_models(settings: Settings) -> list[str]:
    """Primary model first, then optional comma-separated fallbacks."""
    models: list[str] = []
    for raw in [settings.gemini_model, *settings.gemini_fallback_models.split(",")]:
        model = raw.strip()
        if model and model not in models:
            models.append(model)
    return models


def _gemini_completion(
    client: genai.Client,
    messages: list[Message],
    settings: Settings,
    temperature: float,
) -> str:
    system_instruction = next(
        (message["content"] for message in messages if message["role"] == "system"), None
    )
    contents = [
        genai_types.Content(
            role="model" if message["role"] == "assistant" else "user",
            parts=[genai_types.Part(text=message["content"])],
        )
        for message in messages
        if message["role"] != "system"
    ]
    thinking_config = (
        genai_types.ThinkingConfig(thinking_level=settings.gemini_thinking_level)
        if settings.gemini_thinking_level.strip()
        else None
    )
    config = genai_types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        max_output_tokens=settings.llm_max_tokens,
        response_mime_type="application/json",
        response_schema=LLMOutput,
        thinking_config=thinking_config,
    )

    models = _gemini_models(settings)
    for index, model in enumerate(models):
        try:
            response = client.models.generate_content(
                model=model, contents=contents, config=config
            )
        except genai_errors.APIError as exc:
            # Retry a different model when this one is exhausted/unavailable.
            retryable = {404, 429, 500, 502, 503}
            if exc.code in retryable and index < len(models) - 1:
                logger.warning(
                    "Gemini model %s unavailable (%s); trying fallback", model, exc.code
                )
                continue
            raise

        text = response.text or ""
        if not text.strip():
            raise ValueError("The model returned an empty response.")
        if model != settings.gemini_model:
            logger.info("Gemini fallback model used: %s", model)
        return text

    raise ValueError("No Gemini model was available.")


def _groq_completion(
    client: Groq,
    messages: list[Message],
    settings: Settings,
    temperature: float,
) -> str:
    response = client.chat.completions.create(
        model=settings.groq_model,
        messages=messages,
        temperature=temperature,
        max_tokens=settings.llm_max_tokens,
        response_format={"type": "json_object"},
    )
    if not response.choices:
        raise ValueError("The model returned no choices.")
    content = response.choices[0].message.content or ""
    if not content.strip():
        raise ValueError("The model returned an empty response.")
    return content


def _request_completion(
    client: ProviderClient,
    messages: list[Message],
    settings: Settings,
    provider: str,
    *,
    temperature: float | None = None,
) -> str:
    """Make one completion call using the selected provider."""
    resolved_temperature = settings.llm_temperature if temperature is None else temperature
    if provider == "gemini":
        return _gemini_completion(
            cast(genai.Client, client), messages, settings, resolved_temperature
        )
    return _groq_completion(cast(Groq, client), messages, settings, resolved_temperature)


def _parse_llm_response(raw: str) -> CustomizeResponse:
    """Parse JSON, require the full LLM contract, then build the API response."""
    payload = extract_json_object(raw)
    LLMOutput.model_validate(payload)
    return CustomizeResponse.model_validate(payload)


def _validation_message(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        details = []
        for error in exc.errors()[:4]:
            location = ".".join(str(part) for part in error.get("loc", ()))
            details.append(f"{location}: {error.get('msg', 'invalid value')}")
        return "The JSON did not match the schema. " + "; ".join(details)
    return f"The response was not valid JSON: {exc}"


def _map_gemini_error(exc: Exception) -> LLMServiceError:
    if isinstance(exc, httpx.TimeoutException):
        return LLMServiceError(504, "The AI took too long to respond. Please try again.")
    if isinstance(exc, httpx.NetworkError):
        return LLMServiceError(
            502, "We couldn't reach the AI service. Please check your connection and try again."
        )
    if isinstance(exc, genai_errors.APIError):
        code = int(getattr(exc, "code", 0) or 0)
        if code == 429:
            return LLMServiceError(
                429, "The AI service is busy right now. Please wait a moment and try again."
            )
        if code in (401, 403):
            return LLMServiceError(
                503,
                "The AI service rejected its credentials. Check the backend AI configuration.",
            )
        if code == 404:
            return LLMServiceError(
                503,
                "The configured AI model isn't available. Check GEMINI_MODEL in the backend environment.",
            )
        if code == 504:
            return LLMServiceError(504, "The AI took too long to respond. Please try again.")
        if code in (400, 422):
            return LLMServiceError(
                502,
                "The AI service rejected the request. Check the configured Gemini model and try again.",
            )
        return LLMServiceError(502, "The AI service had a temporary problem. Please try again.")
    return LLMServiceError(502, "The AI service returned an unexpected response. Please try again.")


def _map_groq_error(exc: Exception) -> LLMServiceError:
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


def _map_provider_error(exc: Exception, provider: str) -> LLMServiceError:
    """Translate SDK exceptions into safe HTTP errors. Never expose raw details."""
    logger.warning("%s request failed: %s", provider, type(exc).__name__)
    if provider == "gemini":
        return _map_gemini_error(exc)
    return _map_groq_error(exc)


def _normalize_sections(sections: list[SectionName]) -> list[SectionName]:
    """Keep a canonical order and drop duplicates."""
    return [section for section in ALL_SECTIONS if section in sections]


def customize_resume(
    job_description: str,
    resume_text: str,
    sections: list[SectionName],
    *,
    settings: Settings | None = None,
    client: ProviderClient | None = None,
) -> CustomizeResponse:
    """Call the selected LLM, validate the output and retry once if malformed."""
    settings = settings or get_settings()
    provider = _validate_provider(settings)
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

    provider_client = client or _create_client(settings, provider)

    try:
        raw = _request_completion(provider_client, messages, settings, provider)
        try:
            result = _parse_llm_response(raw)
        except (ValueError, ValidationError) as first_error:
            repair_messages = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": build_repair_prompt(raw, _validation_message(first_error))},
            ]
            repaired = _request_completion(
                provider_client, repair_messages, settings, provider, temperature=0.1
            )
            try:
                result = _parse_llm_response(repaired)
            except (ValueError, ValidationError):
                raise LLMServiceError(
                    502,
                    "The AI returned a response we couldn't read. Please try again.",
                ) from None
    except LLMServiceError:
        raise
    except Exception as exc:
        raise _map_provider_error(exc, provider) from exc

    # Guarantee section scoping even if the model ignores the instruction.
    if "summary" not in selected:
        result.customized_resume.summary = result.original_summary
    if "skills" not in selected:
        result.customized_resume.skills = result.original_skills
    if "experience" not in selected:
        result.customized_resume.experience = result.original_experience

    result.sections = selected
    result.truncated = jd_truncated or resume_truncated
    result.warnings = warnings
    return result
