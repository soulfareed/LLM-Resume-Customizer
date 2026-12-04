"""Resume customization and export endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.config import get_settings
from app.schemas import ALL_SECTIONS, CustomizeResponse, ExportRequest, SectionName
from app.services.exporter import export_resume
from app.services.llm_service import LLMServiceError, customize_resume
from app.services.parser import (
    EmptyResumeError,
    ResumeParseError,
    UnsupportedFileTypeError,
    extract_resume_text,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["resume"])

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",  # common fallback from browsers / curl
}


def _parse_sections(raw: str) -> list[SectionName]:
    requested = {part.strip().lower() for part in raw.split(",") if part.strip()}
    unknown = requested - set(ALL_SECTIONS)
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown section(s): {', '.join(sorted(unknown))}.")
    selected = [section for section in ALL_SECTIONS if section in requested]
    if not selected:
        raise HTTPException(status_code=400, detail="Select at least one section to customize.")
    return selected


def _validate_upload(filename: str | None, content_type: str | None, data: bytes) -> None:
    if not filename:
        raise HTTPException(status_code=400, detail="Please attach a PDF or DOCX resume.")
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if suffix not in {"pdf", "docx"}:
        raise HTTPException(
            status_code=415, detail="Unsupported file type. Please upload a PDF or DOCX file."
        )

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=415, detail="Unsupported file type. Please upload a PDF or DOCX file."
        )

    # Guard against a renamed file that is not actually a PDF / DOCX.
    is_pdf = data.startswith(b"%PDF-")
    is_docx = data.startswith(b"PK\x03\x04")
    if (suffix == "pdf" and not is_pdf) or (suffix == "docx" and not is_docx):
        raise HTTPException(
            status_code=400,
            detail=f"This file doesn't look like a valid {suffix.upper()}. Please try another file.",
        )


@router.post("/customize", response_model=CustomizeResponse)
async def customize(
    job_description: str = Form(..., description="The full job description"),
    resume: UploadFile = File(..., description="PDF or DOCX resume, max 5 MB"),
    sections: str = Form(
        default="summary,skills,experience",
        description="Comma-separated sections to customize",
    ),
) -> CustomizeResponse:
    """Parse a resume, tailor it to the JD and return structured results."""
    settings = get_settings()
    jd = job_description.strip()
    if len(jd) < 100:
        raise HTTPException(
            status_code=400,
            detail="Please paste a job description with at least 100 characters.",
        )

    selected_sections = _parse_sections(sections)

    data = await resume.read(settings.max_file_size_bytes + 1)
    if len(data) > settings.max_file_size_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Your file is larger than {settings.max_file_size_mb} MB. Please upload a smaller file.",
        )
    _validate_upload(resume.filename, resume.content_type, data)

    try:
        resume_text = extract_resume_text(resume.filename, data)
    except UnsupportedFileTypeError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except (EmptyResumeError, ResumeParseError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await resume.close()

    try:
        return customize_resume(jd, resume_text, selected_sections)
    except LLMServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/export")
def export(request: ExportRequest) -> Response:
    """Generate a downloadable PDF, DOCX or TXT file."""
    try:
        content, media_type, filename = export_resume(
            request.customized_resume, request.format, request.template
        )
    except Exception as exc:
        logger.exception("Export failed")
        raise HTTPException(status_code=500, detail="We couldn't generate that file. Please try again.") from exc

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(content)),
            "X-Content-Type-Options": "nosniff",
        },
    )
