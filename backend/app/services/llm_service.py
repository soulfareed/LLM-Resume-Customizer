"""Provider-agnostic LLM integration.

Any OpenAI-compatible ``/chat/completions`` endpoint can be used. Change the
base URL, key and model in the environment; no provider-specific code changes.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.schemas import ALL_SECTIONS, CustomizeResponse, LLMOutput, SectionName
from app.services.prompts import SYSTEM_PROMPT, build_repair_prompt, build_user_prompt

logger = logging.getLogger(__name__)

Message = dict[str, str]


class LLMServiceError(Exception):
    """An LLM failure with a safe, user-facing message and HTTP status."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


@dataclass(frozen=True)
class ProviderConfig:
    name: str
    base_url: str
    api_key: str
    model: str
    extra_headers: dict[str, str]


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


def _parse_extra_headers(raw: str, label: str) -> dict[str, str]:
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LLMServiceError(
            503, f"{label} LLM headers must be valid JSON."
        ) from exc
    if not isinstance(data, dict) or any(
        not isinstance(key, str) or not isinstance(value, str) for key, value in data.items()
    ):
        raise LLMServiceError(
            503, f"{label} LLM headers must be a JSON object of string values."
        )
    return data


def _provider_configs(settings: Settings) -> list[ProviderConfig]:
    configs = [
        ProviderConfig(
            name="primary",
            base_url=settings.llm_base_url.strip(),
            api_key=settings.llm_api_key.strip(),
            model=settings.llm_model.strip(),
            extra_headers=_parse_extra_headers(settings.llm_extra_headers, "primary"),
        )
    ]

    fallback_values = (
        settings.llm_fallback_base_url.strip(),
        settings.llm_fallback_api_key.strip(),
        settings.llm_fallback_model.strip(),
    )
    if any(fallback_values):
        if not all(fallback_values):
            logger.warning(
                "Fallback LLM config is incomplete (base URL, key and model are required); ignoring it"
            )
        else:
            configs.append(
                ProviderConfig(
                    name="fallback",
                    base_url=fallback_values[0],
                    api_key=fallback_values[1],
                    model=fallback_values[2],
                    extra_headers=_parse_extra_headers(
                        settings.llm_fallback_extra_headers, "fallback"
                    ),
                )
            )
    return configs


def _create_http_client(config: ProviderConfig, settings: Settings) -> httpx.Client:
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
        **config.extra_headers,
    }
    return httpx.Client(timeout=settings.llm_timeout_seconds, headers=headers)


def _chat_completion(
    client: httpx.Client,
    config: ProviderConfig,
    messages: list[Message],
    settings: Settings,
    temperature: float,
) -> str:
    if not config.base_url or not config.model:
        raise LLMServiceError(503, "LLM_BASE_URL and LLM_MODEL must be configured.")

    response = client.post(
        f"{config.base_url.rstrip('/')}/chat/completions",
        json={
            "model": config.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": settings.llm_max_tokens,
            "stream": False,
        },
    )
    response.raise_for_status()
    payload = response.json()
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("The model returned an unexpected response shape.") from exc
    if not isinstance(content, str) or not content.strip():
        raise ValueError("The model returned an empty response.")
    return content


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


def _map_http_error(exc: Exception) -> LLMServiceError:
    if isinstance(exc, httpx.TimeoutException):
        return LLMServiceError(504, "The AI took too long to respond. Please try again.")
    if isinstance(exc, httpx.NetworkError):
        return LLMServiceError(
            502, "We couldn't reach the AI service. Please check the connection and try again."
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
                "The AI provider rejected its credentials. Check the configured API key.",
            )
        if code == 404:
            return LLMServiceError(
                503,
                "The configured model or endpoint isn't available. Check LLM_MODEL and LLM_BASE_URL.",
            )
        if code in (400, 422):
            return LLMServiceError(
                502,
                "The AI provider rejected the request. Check the configured model and try again.",
            )
        if code >= 500:
            return LLMServiceError(502, "The AI service had a temporary problem. Please try again.")
    return LLMServiceError(502, "The AI service returned an unexpected response. Please try again.")


def _normalize_sections(sections: list[SectionName]) -> list[SectionName]:
    """Keep a canonical order and drop duplicates."""
    return [section for section in ALL_SECTIONS if section in sections]


def _run_provider(
    config: ProviderConfig,
    provider_client: httpx.Client,
    messages: list[Message],
    settings: Settings,
    selected: list[SectionName],
) -> CustomizeResponse:
    """Run one provider with one JSON-repair retry and validate the result."""
    try:
        raw = _chat_completion(
            provider_client, config, messages, settings, settings.llm_temperature
        )
        try:
            result = _parse_llm_response(raw)
        except (ValueError, ValidationError) as first_error:
            repair_messages = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": build_repair_prompt(raw, _validation_message(first_error))},
            ]
            repaired = _chat_completion(
                provider_client, config, repair_messages, settings, temperature=0.1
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
        raise _map_http_error(exc) from exc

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
    clients: dict[str, httpx.Client] | None = None,
) -> CustomizeResponse:
    """Try the configured OpenAI-compatible provider, then the fallback."""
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

    configs = _provider_configs(settings)
    injected = clients or {}
    first_error: LLMServiceError | None = None
    attempted_fallback = False

    for index, config in enumerate(configs):
        provider_client = injected.get(config.name)
        created_client = False
        if provider_client is None:
            if not config.api_key:
                if first_error is None:
                    first_error = LLMServiceError(
                        503,
                        "The AI service isn't configured. Set LLM_API_KEY (or "
                        "LLM_FALLBACK_API_KEY for the fallback provider).",
                    )
                logger.info("Skipping %s provider: no API key configured", config.name)
                continue
            provider_client = _create_http_client(config, settings)
            created_client = True

        if index > 0:
            attempted_fallback = True
            logger.warning("Trying fallback LLM provider (%s)", config.name)

        try:
            result = _run_provider(config, provider_client, messages, settings, selected)
        except LLMServiceError as exc:
            if first_error is None:
                first_error = exc
            logger.warning(
                "%s provider failed (status=%s); trying next provider if available",
                config.name,
                exc.status_code,
            )
            continue
        finally:
            if created_client:
                provider_client.close()

        result.sections = selected
        result.truncated = jd_truncated or resume_truncated
        result.warnings = warnings
        if index > 0:
            logger.info("Fallback LLM provider succeeded (%s)", config.name)
        return result

    if attempted_fallback:
        raise LLMServiceError(
            502, "All configured AI providers are temporarily unavailable. Please try again shortly."
        )
    if first_error is not None:
        raise first_error
    raise LLMServiceError(
        503, "No AI provider is configured. Set LLM_API_KEY and LLM_BASE_URL."
    )
