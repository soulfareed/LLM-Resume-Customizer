"""Smoke tests for PDF, DOCX and TXT export templates."""

from __future__ import annotations

import io

import pdfplumber
import pytest
from docx import Document

from app.schemas import CustomizedResume, ExperienceItem
from app.services.exporter import build_docx, build_pdf, build_txt, export_resume

RESUME = CustomizedResume(
    name="Jordan Blake",
    contact="jordan@example.com | 555-0100",
    summary="Backend engineer focused on reliable payment APIs.",
    skills=["Python", "FastAPI", "PostgreSQL"],
    experience=[
        ExperienceItem(
            title="Backend Engineer",
            company="Acme",
            dates="2021 - Present",
            bullets=["Built a payments API used by 40,000 customers."],
        )
    ],
    education=[],
    projects=[],
    certifications=["AWS Certified Developer"],
)

TEMPLATES = ["classic", "modern", "minimal"]


@pytest.mark.parametrize("template", TEMPLATES)
def test_pdf_export_is_readable(template: str) -> None:
    data = build_pdf(RESUME, template)  # type: ignore[arg-type]
    assert data.startswith(b"%PDF-")
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    assert "Jordan Blake" in text
    assert "FastAPI" in text


@pytest.mark.parametrize("template", TEMPLATES)
def test_docx_export_reopens(template: str) -> None:
    data = build_docx(RESUME, template)  # type: ignore[arg-type]
    assert data.startswith(b"PK")
    document = Document(io.BytesIO(data))
    paragraphs = "\n".join(paragraph.text for paragraph in document.paragraphs)
    table_text = "\n".join(
        cell.text for table in document.tables for row in table.rows for cell in row.cells
    )
    text = paragraphs + "\n" + table_text
    assert "Jordan Blake" in text
    assert "Built a payments API" in text


@pytest.mark.parametrize("template", TEMPLATES)
def test_txt_export_contains_sections(template: str) -> None:
    data, media_type, filename = export_resume(
        RESUME, "txt", template  # type: ignore[arg-type]
    )
    text = data.decode()
    assert "EXPERIENCE" in text
    assert filename.endswith(f"_{template.title()}.txt")
    assert media_type.startswith("text/plain")


@pytest.mark.parametrize("template", TEMPLATES)
def test_filename_contains_selected_template(template: str) -> None:
    _, _, filename = export_resume(RESUME, "pdf", template)  # type: ignore[arg-type]
    assert template.title() in filename
    assert filename.endswith(".pdf")
