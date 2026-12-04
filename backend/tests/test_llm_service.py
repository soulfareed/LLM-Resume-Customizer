"""Tests for the generic OpenAI-compatible LLM layer.

These tests do not call any real provider; a fake HTTP client exercises the
success, repair, fallback and validation paths.
"""

from __future__ import annotations

import copy
import json
from typing import Any

import httpx
import pytest

from app.config import Settings
from app.schemas import CustomizeResponse
from app.services import llm_service

VALID_PAYLOAD: dict[str, Any] = {
    "customized_resume": {
        "name": "Jordan Blake",
        "contact": "jordan@example.com",
        "summary": "Backend engineer focused on reliable payment APIs.",
        "skills": ["Python", "FastAPI"],
        "experience": [
            {
                "title": "Backend Engineer",
                "company": "Acme",
                "dates": "2021 - Present",
                "bullets": ["Built a payments API used by 40,000 customers."],
            }
        ],
        "education": [
            {
                "degree": "BSc Computer Science",
                "institution": "State University",
                "dates": "2020",
            }
        ],
        "projects": [],
        "certifications": [],
    },
    "original_summary": "Backend engineer with six years of experience.",
    "original_skills": ["Python", "FastAPI"],
    "original_experience": [
        {
            "title": "Backend Engineer",
            "company": "Acme",
            "dates": "2021 - Present",
            "bullets": ["Built a payments API used by 40,000 customers."],
        }
    ],
    "matched_skills": ["Python", "FastAPI"],
    "missing_keywords": ["Kubernetes"],
    "changes_summary": ["Repositioned the summary around payments."],
    "match_score": 82,
}


class FakeResponse:
    def __init__(self, payload: Any, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code
        self.request = httpx.Request("POST", "https://provider.test/v1/chat/completions")

    def json(self) -> Any:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                "provider error",
                request=self.request,
                response=httpx.Response(self.status_code, request=self.request),
            )


class FakeClient:
    """Minimal httpx.Client stand-in for the chat completions call."""

    def __init__(self, *responses: str | int) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []
        self.closed = False

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        item = self.responses.pop(0)
        if isinstance(item, int):
            return FakeResponse({}, item)
        return FakeResponse({"choices": [{"message": {"content": item}}]})

    def close(self) -> None:
        self.closed = True


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "llm_base_url": "https://provider.test/v1",
        "llm_api_key": "test-key",
        "llm_model": "test-model",
        "llm_extra_headers": "",
        "llm_fallback_base_url": "",
        "llm_fallback_api_key": "",
        "llm_fallback_model": "",
        "llm_fallback_extra_headers": "",
    }
    values.update(overrides)
    return Settings(**values)


def run_customize(
    client: FakeClient,
    *,
    settings: Settings | None = None,
    sections: list[str] | None = None,
):
    return llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        sections or ["summary", "skills", "experience"],  # type: ignore[arg-type]
        settings=settings or make_settings(),
        clients={"primary": client},  # type: ignore[arg-type]
    )


def test_extract_json_handles_code_fences_and_prose() -> None:
    assert (
        llm_service.extract_json_object(
            f"```json\n{json.dumps(VALID_PAYLOAD)}\n```"
        )["match_score"]
        == 82
    )
    assert (
        llm_service.extract_json_object(f"Here you go: {json.dumps(VALID_PAYLOAD)}")[
            "match_score"
        ]
        == 82
    )


def test_successful_openai_compatible_call() -> None:
    client = FakeClient(json.dumps(VALID_PAYLOAD))
    result = run_customize(client)

    assert result.match_score == 82
    assert len(client.calls) == 1
    assert client.calls[0]["url"] == "https://provider.test/v1/chat/completions"
    assert client.calls[0]["json"]["model"] == "test-model"
    assert client.calls[0]["json"]["messages"][0]["role"] == "system"


def test_repair_retry_succeeds_after_invalid_json() -> None:
    client = FakeClient("this is not json", json.dumps(VALID_PAYLOAD))
    result = run_customize(client)

    assert result.match_score == 82
    assert len(client.calls) == 2
    repair_message = client.calls[1]["json"]["messages"][-1]["content"]
    assert "corrected response" in repair_message


def test_repair_failure_returns_friendly_502() -> None:
    client = FakeClient("still not json", "nope")
    with pytest.raises(llm_service.LLMServiceError) as exc_info:
        run_customize(client, sections=["summary"])

    assert exc_info.value.status_code == 502
    assert "couldn't read" in exc_info.value.message
    assert len(client.calls) == 2


def test_missing_key_returns_503() -> None:
    settings = make_settings(llm_api_key="")
    with pytest.raises(llm_service.LLMServiceError) as exc_info:
        llm_service.customize_resume(
            "A" * 150,
            "B" * 150,
            ["summary"],
            settings=settings,
        )
    assert exc_info.value.status_code == 503
    assert "LLM_API_KEY" in exc_info.value.message


def test_provider_failure_falls_back_to_second_openai_compatible_api() -> None:
    primary = FakeClient(429)
    fallback = FakeClient(json.dumps(VALID_PAYLOAD))
    settings = make_settings(
        llm_fallback_base_url="https://fallback.test/v1",
        llm_fallback_api_key="test-fallback-key",
        llm_fallback_model="fallback-model",
    )

    result = llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        ["summary", "skills", "experience"],
        settings=settings,
        clients={"primary": primary, "fallback": fallback},  # type: ignore[arg-type]
    )

    assert result.match_score == 82
    assert len(primary.calls) == 1
    assert len(fallback.calls) == 1
    assert fallback.calls[0]["url"] == "https://fallback.test/v1/chat/completions"
    assert fallback.calls[0]["json"]["model"] == "fallback-model"


def test_truncation_is_reported() -> None:
    client = FakeClient(json.dumps(VALID_PAYLOAD))
    settings = make_settings(max_jd_chars=120, max_resume_chars=120)
    result = run_customize(client, settings=settings, sections=["summary"])

    assert result.truncated is True
    assert len(result.warnings) == 2
    assert "120" in result.warnings[0]


def test_missing_diff_fields_triggers_repair() -> None:
    incomplete = copy.deepcopy(VALID_PAYLOAD)
    del incomplete["original_skills"]
    client = FakeClient(json.dumps(incomplete), json.dumps(VALID_PAYLOAD))
    result = run_customize(client)

    assert result.match_score == 82
    assert len(client.calls) == 2


def test_unselected_sections_are_enforced() -> None:
    payload = copy.deepcopy(VALID_PAYLOAD)
    payload["customized_resume"]["summary"] = "Changed summary that should survive."
    payload["customized_resume"]["skills"] = ["Invented skill"]
    payload["customized_resume"]["experience"][0]["bullets"] = ["Changed bullet"]
    payload["original_summary"] = "Faithful original summary."

    client = FakeClient(json.dumps(payload))
    result = run_customize(client, sections=["summary"])

    assert result.customized_resume.summary == "Changed summary that should survive."
    assert result.customized_resume.skills == ["Python", "FastAPI"]
    assert result.customized_resume.experience[0].bullets == [
        "Built a payments API used by 40,000 customers."
    ]


def test_match_score_is_clamped_and_coerced() -> None:
    payload = copy.deepcopy(VALID_PAYLOAD)
    payload["match_score"] = "140"
    assert CustomizeResponse.model_validate(payload).match_score == 100

    payload["match_score"] = "not a number"
    assert CustomizeResponse.model_validate(payload).match_score == 0
