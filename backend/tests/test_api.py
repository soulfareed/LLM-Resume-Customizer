"""Lightweight API tests with the LLM layer stubbed out."""

from __future__ import annotations

import io

from docx import Document
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import CustomizeResponse, CustomizedResume

client = TestClient(app)


def sample_docx() -> bytes:
    document = Document()
    for line in [
        "Jordan Blake",
        "jordan@example.com | 555-0100",
        "Backend engineer with six years of experience building Python APIs.",
        "Skills: Python, FastAPI, PostgreSQL, Docker, AWS",
        "Built a payments API used by 40,000 customers, reducing latency by 32%.",
    ]:
        document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def fake_customize(*args: object, **kwargs: object) -> CustomizeResponse:
    return CustomizeResponse(
        customized_resume=CustomizedResume(name="Jordan Blake", summary="Tailored summary."),
        matched_skills=["Python"],
        missing_keywords=["Kubernetes"],
        changes_summary=["Repositioned the summary."],
        match_score=80,
        sections=["summary"],
    )


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_customize_rejects_short_jd() -> None:
    response = client.post(
        "/api/customize",
        data={"job_description": "too short"},
        files={
            "resume": (
                "resume.docx",
                sample_docx(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 400
    assert "100 characters" in response.json()["detail"]


def test_customize_rejects_wrong_file_type() -> None:
    response = client.post(
        "/api/customize",
        data={"job_description": "A" * 150},
        files={"resume": ("resume.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 415


def test_customize_success_with_stubbed_llm(monkeypatch: object) -> None:
    monkeypatch.setattr(  # type: ignore[attr-defined]
        "app.routers.resume.customize_resume", fake_customize
    )
    response = client.post(
        "/api/customize",
        data={"job_description": "A" * 150, "sections": "summary"},
        files={
            "resume": (
                "resume.docx",
                sample_docx(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["match_score"] == 80
    assert body["sections"] == ["summary"]


def test_export_returns_attachment() -> None:
    response = client.post(
        "/api/export",
        json={
            "customized_resume": {"name": "Jordan Blake", "summary": "Hello"},
            "format": "txt",
            "template": "modern",
        },
    )
    assert response.status_code == 200
    assert response.headers["content-disposition"].startswith("attachment;")
    assert "Modern" in response.headers["content-disposition"]
    assert "JORDAN" in response.text


def test_export_rejects_unknown_template() -> None:
    response = client.post(
        "/api/export",
        json={
            "customized_resume": {"name": "Jordan Blake", "summary": "Hello"},
            "format": "txt",
            "template": "not-a-template",
        },
    )
    assert response.status_code == 422
