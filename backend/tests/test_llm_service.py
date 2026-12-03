"""Tests for JSON extraction, validation and the single repair retry."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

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
        "education": [{"degree": "BSc Computer Science", "institution": "State University", "dates": "2020"}],
        "projects": [],
        "certifications": [],
    },
    "matched_skills": ["Python", "FastAPI"],
    "missing_keywords": ["Kubernetes"],
    "changes_summary": ["Repositioned the summary around payments."],
    "match_score": 82,
}


class FakeCompletions:
    def __init__(self, responses: list[str]) -> None:
        self.responses = iter(responses)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        content = next(self.responses)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
        )


def fake_client(*responses: str) -> SimpleNamespace:
    completions = FakeCompletions(list(responses))
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def test_extract_json_handles_code_fences_and_prose() -> None:
    import json

    assert llm_service.extract_json_object(f"```json\n{json.dumps(VALID_PAYLOAD)}\n```")["match_score"] == 82
    assert llm_service.extract_json_object(f"Here you go: {json.dumps(VALID_PAYLOAD)}")["match_score"] == 82


def test_repair_retry_succeeds_after_invalid_json() -> None:
    import json

    client = fake_client("this is not json", json.dumps(VALID_PAYLOAD))
    result = llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        ["summary", "skills", "experience"],
        settings=Settings(groq_api_key="test"),
        client=client,  # type: ignore[arg-type]
    )

    assert result.match_score == 82
    assert result.sections == ["summary", "skills", "experience"]
    assert len(client.chat.completions.calls) == 2
    repair_message = client.chat.completions.calls[1]["messages"][-1]["content"]
    assert "corrected response" in repair_message


def test_repair_failure_returns_friendly_502() -> None:
    client = fake_client("still not json", "nope")
    with pytest.raises(llm_service.LLMServiceError) as exc_info:
        llm_service.customize_resume(
            "A" * 150,
            "B" * 150,
            ["summary"],
            settings=Settings(groq_api_key="test"),
            client=client,  # type: ignore[arg-type]
        )

    assert exc_info.value.status_code == 502
    assert "couldn't read" in exc_info.value.message
    assert len(client.chat.completions.calls) == 2


def test_missing_api_key_returns_503() -> None:
    with pytest.raises(llm_service.LLMServiceError) as exc_info:
        llm_service.customize_resume(
            "A" * 150,
            "B" * 150,
            ["summary"],
            settings=Settings(groq_api_key=""),
        )
    assert exc_info.value.status_code == 503
    assert "GROQ_API_KEY" in exc_info.value.message


def test_truncation_is_reported() -> None:
    import json

    client = fake_client(json.dumps(VALID_PAYLOAD))
    settings = Settings(groq_api_key="test", max_jd_chars=120, max_resume_chars=120)
    result = llm_service.customize_resume(
        "A" * 500,
        "B" * 500,
        ["summary"],
        settings=settings,
        client=client,  # type: ignore[arg-type]
    )

    assert result.truncated is True
    assert len(result.warnings) == 2
    assert "120" in result.warnings[0]


def test_match_score_is_clamped_and_coerced() -> None:
    payload = copy.deepcopy(VALID_PAYLOAD)
    payload["match_score"] = "140"
    assert CustomizeResponse.model_validate(payload).match_score == 100

    payload["match_score"] = "not a number"
    assert CustomizeResponse.model_validate(payload).match_score == 0
