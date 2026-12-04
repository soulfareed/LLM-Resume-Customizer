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
    NotFoundError,
    RateLimitError,
)
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.schemas import ALL_SECTIONS, CustomizeResponse, LLMOutput, SectionName
from app.services.prompts import SYSTEM_PROMPT, build_repair_prompt, build_user_prompt

logger = logging.getLogger(__name__)

Message = dict[str, str]
ProviderClient = Groq | genai.Client | httpx.Client
SUPPORTED_PROVIDERS = {"openrouter", "gemini", "groq"}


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
    if provider == "openrouter":
        key = settings.openrouter_api_key.strip()
        if not key:
            raise LLMServiceError(
                503, "The AI service isn't configured yet. Add OPENROUTER_API_KEY."
            )
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "X-Title": "Resume Customizer",
        }
        if settings.openrouter_referer.strip():
            headers["HTTP-Referer"] = settings.openrouter_referer.strip()
        return httpx.Client(timeout=settings.llm_timeout_seconds, headers=headers)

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


def _openrouter_completion(
    client: httpx.Client,
    messages: list[Message],
    settings: Settings,
    temperature: float,
) -> str:
    """Call OpenRouter's OpenAI-compatible chat completions endpoint."""
    response = client.post(
        f"{settings.openrouter_base_url.rstrip('/')}/chat/completions",
        json={
            "model": settings.openrouter_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": settings.llm_max_tokens,
            "stream": False,
        },
    )
    response.raise_for_status()
    payload = response.json()
    try:
        content = payload["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("The model returned an unexpected response shape.") from exc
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
    if provider == "openrouter":
        return _openrouter_completion(
            cast(httpx.Client, client), messages, settings, resolved_temperature
        )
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
    if isinstance(exc, NotFoundError):
        return LLMServiceError(
            503,
            "The configured Groq model isn't available. Check GROQ_MODEL in the backend environment.",
        )
    if isinstance(exc, BadRequestError):
        return LLMServiceError(
            502, "The AI service rejected the request. Please shorten the inputs and try again."
        )
    if isinstance(exc, (InternalServerError, APIStatusError)):
        return LLMServiceError(502, "The AI service had a temporary problem. Please try again.")
    return LLMServiceError(502, "The AI service returned an unexpected response. Please try again.")


def _map_openrouter_error(exc: Exception) -> LLMServiceError:
    if isinstance(exc, httpx.TimeoutException):
        return LLMServiceError(504, "The AI took too long to respond. Please try again.")
    if isinstance(exc, httpx.NetworkError):
        return LLMServiceError(
            502, "We couldn't reach the AI service. Please check your connection and try again."
        )
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code == 429:
            return LLMServiceError(
                429, "The AI service is busy right now. Please wait a moment and try again."
            )
        if code in (401, 403):
            return LLMServiceError(
                503,
                "OpenRouter rejected its credentials or the model is not available to this key.",
            )
        if code == 404:
            return LLMServiceError(
                503,
                "The configured OpenRouter model isn't available. Check OPENROUTER_MODEL.",
            )
        if code in (400, 422):
            return LLMServiceError(
                502,
                "OpenRouter rejected the request. Check the configured free model and try again.",
            )
        if code >= 500:
            return LLMServiceError(502, "The AI service had a temporary problem. Please try again.")
    return LLMServiceError(502, "The AI service returned an unexpected response. Please try again.")


def _map_provider_error(exc: Exception, provider: str) -> LLMServiceError:
    """Translate SDK exceptions into safe HTTP errors. Never expose raw details."""
    if isinstance(exc, httpx.HTTPStatusError):
        logger.warning(
            "%s request failed: HTTP %s", provider, exc.response.status_code
        )
    else:
        logger.warning("%s request failed: %s", provider, type(exc).__name__)
    if provider == "openrouter":
        return _map_openrouter_error(exc)
    if provider == "gemini":
        return _map_gemini_error(exc)
    return _map_groq_error(exc)


def _normalize_sections(sections: list[SectionName]) -> list[SectionName]:
    """Keep a canonical order and drop duplicates."""
    return [section for section in ALL_SECTIONS if section in sections]


def _provider_chain(settings: Settings) -> list[str]:
    """Primary provider first, then configured fallback providers."""
    chain = [_validate_provider(settings)]
    for raw in settings.llm_fallback_providers.split(","):
        provider = raw.strip().lower()
        if provider in SUPPORTED_PROVIDERS and provider not in chain:
            chain.append(provider)
    return chain


def _has_credentials(settings: Settings, provider: str) -> bool:
    if provider == "openrouter":
        return bool(settings.openrouter_api_key.strip())
    if provider == "gemini":
        return bool(settings.gemini_api_key.strip())
    return bool(settings.groq_api_key.strip())


def _missing_key_error(provider: str) -> LLMServiceError:
    key = {
        "openrouter": "OPENROUTER_API_KEY",
        "gemini": "GEMINI_API_KEY",
        "groq": "GROQ_API_KEY",
    }.get(provider, "OPENROUTER_API_KEY")
    return LLMServiceError(
        503,
        f"The AI service isn't configured yet. Add {key} to the backend environment.",
    )


def _run_provider(
    provider: str,
    provider_client: ProviderClient,
    messages: list[Message],
    settings: Settings,
    selected: list[SectionName],
) -> CustomizeResponse:
    """Run one provider with one JSON-repair retry and validate the result."""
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
    return result


def customize_resume(
    job_description: str,
    resume_text: str,
    sections: list[SectionName],
    *,
    settings: Settings | None = None,
    client: ProviderClient | None = None,
    clients: dict[str, ProviderClient] | None = None,
) -> CustomizeResponse:
    """Try the primary provider, then fall back across providers (e.g. Groq)."""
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

    providers = _provider_chain(settings)
    primary = providers[0]
    injected = dict(clients or {})
    if client is not None:
        injected.setdefault(primary, client)

    first_error: LLMServiceError | None = None
    attempted_fallback = False

    for index, provider in enumerate(providers):
        provider_client = injected.get(provider)
        if provider_client is None:
            if not _has_credentials(settings, provider):
                if first_error is None:
                    first_error = _missing_key_error(provider)
                logger.info("Skipping provider %s: no credentials configured", provider)
                continue
            provider_client = _create_client(settings, provider)

        if index > 0:
            attempted_fallback = True
            logger.warning("Trying fallback AI provider: %s", provider)

        try:
            result = _run_provider(provider, provider_client, messages, settings, selected)
        except LLMServiceError as exc:
            if first_error is None:
                first_error = exc
            logger.warning(
                "Provider %s failed (status=%s); trying next provider if available",
                provider,
                exc.status_code,
            )
            continue

        result.sections = selected
        result.truncated = jd_truncated or resume_truncated
        result.warnings = warnings
        if provider != primary:
            logger.info("Fallback AI provider succeeded: %s", provider)
        return result

    if attempted_fallback:
        raise LLMServiceError(
            502, "All AI providers are temporarily unavailable. Please try again shortly."
        )
    if first_error is not None:
        raise first_error
    raise LLMServiceError(
        503, "No AI provider is configured. Add GEMINI_API_KEY or GROQ_API_KEY."
    )
