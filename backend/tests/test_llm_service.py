"""Tests for JSON extraction, validation and the single repair retry."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest

from app.config import Settings
from app.schemas import CustomizeResponse, LLMOutput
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


class FakeGeminiModels:
    def __init__(self, responses: list[str]) -> None:
        self.responses = iter(responses)
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> SimpleNamespace:
        self.calls.append(kwargs)
        return SimpleNamespace(text=next(self.responses))


def fake_gemini_client(*responses: str) -> SimpleNamespace:
    return SimpleNamespace(models=FakeGeminiModels(list(responses)))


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
        settings=Settings(llm_provider="groq", groq_api_key="test"),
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
            settings=Settings(llm_provider="groq", groq_api_key="test"),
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
            settings=Settings(llm_provider="groq", groq_api_key=""),
        )
    assert exc_info.value.status_code == 503
    assert "GROQ_API_KEY" in exc_info.value.message


def test_missing_gemini_key_returns_503() -> None:
    with pytest.raises(llm_service.LLMServiceError) as exc_info:
        llm_service.customize_resume(
            "A" * 150,
            "B" * 150,
            ["summary"],
            settings=Settings(llm_provider="gemini", gemini_api_key=""),
        )
    assert exc_info.value.status_code == 503
    assert "GEMINI_API_KEY" in exc_info.value.message


def test_provider_is_dynamic() -> None:
    assert (
        Settings(
            _env_file=None, llm_provider="", openrouter_api_key="o", gemini_api_key="g"
        ).provider
        == "openrouter"
    )
    assert (
        Settings(_env_file=None, llm_provider="", gemini_api_key="g", groq_api_key="r").provider
        == "gemini"
    )
    assert (
        Settings(_env_file=None, llm_provider="groq", gemini_api_key="g", groq_api_key="r").provider
        == "groq"
    )
    assert (
        Settings(_env_file=None, llm_provider="", gemini_api_key="", groq_api_key="r").provider
        == "groq"
    )


class FakeOpenRouterResponse:
    def __init__(self, content: str) -> None:
        self.status_code = 200
        self._content = content

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return {"choices": [{"message": {"content": self._content}}]}


class FakeOpenRouterClient:
    def __init__(self, content: str) -> None:
        self.response = FakeOpenRouterResponse(content)
        self.calls: list[dict[str, Any]] = []

    def post(self, url: str, **kwargs: Any) -> FakeOpenRouterResponse:
        self.calls.append({"url": url, **kwargs})
        return self.response


def test_openrouter_completion() -> None:
    import json

    client = FakeOpenRouterClient(json.dumps(VALID_PAYLOAD))
    settings = Settings(
        llm_provider="openrouter",
        openrouter_api_key="test",
        openrouter_model="google/gemma-4-31b-it:free",
        llm_fallback_providers="",
    )
    result = llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        ["summary", "skills", "experience"],
        settings=settings,
        clients={"openrouter": client},  # type: ignore[arg-type]
    )

    assert result.match_score == 82
    assert len(client.calls) == 1
    assert client.calls[0]["url"].endswith("/chat/completions")
    assert client.calls[0]["json"]["model"] == "google/gemma-4-31b-it:free"
    assert client.calls[0]["json"]["messages"][0]["role"] == "system"


def test_gemini_uses_json_schema_and_returns_result() -> None:
    import json

    client = fake_gemini_client(json.dumps(VALID_PAYLOAD))
    settings = Settings(
        llm_provider="gemini",
        gemini_api_key="test",
        gemini_model="gemini-3.5-flash",
    )
    result = llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        ["summary"],
        settings=settings,
        client=client,  # type: ignore[arg-type]
    )

    assert result.match_score == 82
    assert result.original_summary.startswith("Backend engineer")
    assert len(client.models.calls) == 1
    request = client.models.calls[0]
    assert request["model"] == "gemini-3.5-flash"
    assert request["config"].response_mime_type == "application/json"
    assert request["config"].response_schema is LLMOutput


def test_truncation_is_reported() -> None:
    import json

    client = fake_client(json.dumps(VALID_PAYLOAD))
    settings = Settings(
        llm_provider="groq", groq_api_key="test", max_jd_chars=120, max_resume_chars=120
    )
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


def test_missing_diff_fields_triggers_repair() -> None:
    import json

    incomplete = copy.deepcopy(VALID_PAYLOAD)
    del incomplete["original_skills"]
    client = fake_client(json.dumps(incomplete), json.dumps(VALID_PAYLOAD))
    result = llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        ["summary", "skills", "experience"],
        settings=Settings(llm_provider="groq", groq_api_key="test"),
        client=client,  # type: ignore[arg-type]
    )

    assert result.match_score == 82
    assert len(client.chat.completions.calls) == 2


def test_gemini_falls_back_when_primary_is_out_of_quota() -> None:
    import json

    class FallbackModels:
        def __init__(self) -> None:
            self.models: list[str] = []

        def generate_content(self, **kwargs: Any) -> SimpleNamespace:
            self.models.append(kwargs["model"])
            if kwargs["model"] == "primary-model":
                raise llm_service.genai_errors.APIError(
                    429,
                    {
                        "error": {
                            "code": 429,
                            "message": "quota exceeded",
                            "status": "RESOURCE_EXHAUSTED",
                        }
                    },
                )
            return SimpleNamespace(text=json.dumps(VALID_PAYLOAD))

    client = SimpleNamespace(models=FallbackModels())
    settings = Settings(
        llm_provider="gemini",
        gemini_api_key="test",
        gemini_model="primary-model",
        gemini_fallback_models="fallback-model,another-model",
    )
    result = llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        ["summary", "skills", "experience"],
        settings=settings,
        client=client,  # type: ignore[arg-type]
    )

    assert result.match_score == 82
    assert client.models.models == ["primary-model", "fallback-model"]


def test_falls_back_to_groq_when_gemini_fails() -> None:
    import json

    class FailingGeminiModels:
        def __init__(self) -> None:
            self.calls = 0

        def generate_content(self, **kwargs: Any) -> SimpleNamespace:
            self.calls += 1
            raise llm_service.genai_errors.APIError(
                429,
                {
                    "error": {
                        "code": 429,
                        "message": "quota exceeded",
                        "status": "RESOURCE_EXHAUSTED",
                    }
                },
            )

    gemini_models = FailingGeminiModels()
    groq_client = fake_client(json.dumps(VALID_PAYLOAD))
    settings = Settings(
        llm_provider="gemini",
        gemini_api_key="test",
        gemini_fallback_models="",
        groq_api_key="test",
        llm_fallback_providers="groq",
    )

    result = llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        ["summary", "skills", "experience"],
        settings=settings,
        clients={
            "gemini": SimpleNamespace(models=gemini_models),
            "groq": groq_client,
        },  # type: ignore[arg-type]
    )

    assert result.match_score == 82
    assert gemini_models.calls == 1
    assert len(groq_client.chat.completions.calls) == 1
    assert result.sections == ["summary", "skills", "experience"]


def test_unselected_sections_are_enforced() -> None:
    import json

    payload = copy.deepcopy(VALID_PAYLOAD)
    payload["customized_resume"]["summary"] = "Changed summary that should survive."
    payload["customized_resume"]["skills"] = ["Invented skill"]
    payload["customized_resume"]["experience"][0]["bullets"] = ["Changed bullet"]
    payload["original_summary"] = "Faithful original summary."

    client = fake_client(json.dumps(payload))
    result = llm_service.customize_resume(
        "A" * 150,
        "B" * 150,
        ["summary"],
        settings=Settings(llm_provider="groq", groq_api_key="test"),
        client=client,  # type: ignore[arg-type]
    )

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
