"""Generate download-ready PDF, DOCX and TXT files from a customized resume."""

from __future__ import annotations

import io
import re
from html import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph as DocxParagraph
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from app.schemas import CustomizedResume, ExportFormat

INK = "#111827"
MUTED = "#4B5563"
RULE = "#D1D5DB"


def _safe_filename(resume: CustomizedResume, extension: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9]+", "_", resume.name).strip("_")
    return f"{stem or 'Resume'}_Resume.{extension}"


def _clean(value: str) -> str:
    return " ".join(value.split())


def _contact_line(contact: str) -> str:
    return "  |  ".join(line.strip() for line in contact.splitlines() if line.strip())


# --------------------------------------------------------------------------- #
# PDF
# --------------------------------------------------------------------------- #

def _pdf_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "name": ParagraphStyle(
            "ResumeName",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=25,
            alignment=TA_LEFT,
            textColor=colors.HexColor(INK),
            spaceAfter=2,
        ),
        "contact": ParagraphStyle(
            "ResumeContact",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=colors.HexColor(MUTED),
            spaceAfter=4,
        ),
        "section": ParagraphStyle(
            "ResumeSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor(INK),
            spaceBefore=10,
            spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "ResumeBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#1F2937"),
            spaceAfter=3,
        ),
        "role": ParagraphStyle(
            "ResumeRole",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=colors.HexColor(INK),
            spaceBefore=5,
            spaceAfter=1,
            keepWithNext=True,
        ),
        "meta": ParagraphStyle(
            "ResumeMeta",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8.8,
            leading=12,
            textColor=colors.HexColor(MUTED),
            spaceAfter=2,
        ),
        "bullet": ParagraphStyle(
            "ResumeBullet",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.3,
            leading=13,
            textColor=colors.HexColor("#1F2937"),
            leftIndent=12,
            bulletIndent=0,
            spaceAfter=1.5,
        ),
    }


def _pdf_section(title: str, styles: dict[str, ParagraphStyle]) -> list[object]:
    return [
        Paragraph(title.upper(), styles["section"]),
        HRFlowable(width="100%", thickness=0.6, color=colors.HexColor(RULE), spaceBefore=1, spaceAfter=6),
    ]


def _pdf_footer(canvas: Canvas, doc: SimpleDocTemplate) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#9CA3AF"))
    canvas.drawCentredString(LETTER[0] / 2, 0.45 * inch, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(resume: CustomizedResume) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"{resume.name} — Resume",
        author=resume.name or "Resume",
    )
    styles = _pdf_styles()
    story: list[object] = []

    if resume.name:
        story.append(Paragraph(escape(_clean(resume.name)), styles["name"]))
    contact = _contact_line(resume.contact)
    if contact:
        story.append(Paragraph(escape(contact), styles["contact"]))

    if resume.summary:
        story.extend(_pdf_section("Professional Summary", styles))
        story.append(Paragraph(escape(_clean(resume.summary)), styles["body"]))

    if resume.skills:
        story.extend(_pdf_section("Skills", styles))
        story.append(Paragraph(escape(" · ".join(resume.skills)), styles["body"]))

    if resume.experience:
        story.extend(_pdf_section("Experience", styles))
        for role in resume.experience:
            heading = " — ".join(part for part in [_clean(role.title), _clean(role.company)] if part)
            if heading:
                story.append(Paragraph(escape(heading), styles["role"]))
            if role.dates:
                story.append(Paragraph(escape(_clean(role.dates)), styles["meta"]))
            for bullet in role.bullets:
                story.append(Paragraph(escape(_clean(bullet)), styles["bullet"], bulletText="•"))

    if resume.education:
        story.extend(_pdf_section("Education", styles))
        for item in resume.education:
            degree = _clean(item.degree) or "Degree"
            story.append(Paragraph(escape(degree), styles["role"]))
            meta = " · ".join(part for part in [_clean(item.institution), _clean(item.dates)] if part)
            if meta:
                story.append(Paragraph(escape(meta), styles["meta"]))

    if resume.projects:
        story.extend(_pdf_section("Projects", styles))
        for project in resume.projects:
            if project.name:
                story.append(Paragraph(escape(_clean(project.name)), styles["role"]))
            for bullet in project.bullets:
                story.append(Paragraph(escape(_clean(bullet)), styles["bullet"], bulletText="•"))

    if resume.certifications:
        story.extend(_pdf_section("Certifications", styles))
        for certification in resume.certifications:
            story.append(
                Paragraph(escape(_clean(certification)), styles["bullet"], bulletText="•")
            )

    if not story:
        story.append(Spacer(1, 1))
        story.append(Paragraph("This resume is empty.", styles["body"]))

    doc.build(story, onFirstPage=_pdf_footer, onLaterPages=_pdf_footer)
    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# DOCX
# --------------------------------------------------------------------------- #

def _add_bottom_border(paragraph: DocxParagraph) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "4")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "D1D5DB")
    borders.append(bottom)
    p_pr.append(borders)


def _docx_section(document: Document, title: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(4)
    run = paragraph.add_run(title.upper())
    run.bold = True
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x11, 0x18, 0x27)
    _add_bottom_border(paragraph)


def _docx_bullet(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(text, style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(1.5)
    paragraph.paragraph_format.left_indent = Inches(0.25)


def build_docx(resume: CustomizedResume) -> bytes:
    document = Document()
    section = document.sections[0]
    section.left_margin = section.right_margin = Inches(0.75)
    section.top_margin = section.bottom_margin = Inches(0.65)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(0x1F, 0x29, 0x37)

    if resume.name:
        paragraph = document.add_paragraph()
        run = paragraph.add_run(_clean(resume.name))
        run.bold = True
        run.font.size = Pt(21)
        run.font.color.rgb = RGBColor(0x11, 0x18, 0x27)
        paragraph.paragraph_format.space_after = Pt(2)

    if resume.contact:
        paragraph = document.add_paragraph()
        run = paragraph.add_run(_contact_line(resume.contact))
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0x4B, 0x55, 0x63)
        paragraph.paragraph_format.space_after = Pt(2)

    if resume.summary:
        _docx_section(document, "Professional Summary")
        document.add_paragraph(_clean(resume.summary))

    if resume.skills:
        _docx_section(document, "Skills")
        document.add_paragraph(" · ".join(resume.skills))

    if resume.experience:
        _docx_section(document, "Experience")
        for role in resume.experience:
            heading = " — ".join(part for part in [_clean(role.title), _clean(role.company)] if part)
            if heading:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(heading)
                run.bold = True
                paragraph.paragraph_format.space_before = Pt(6)
                paragraph.paragraph_format.space_after = Pt(0)
            if role.dates:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(_clean(role.dates))
                run.italic = True
                run.font.size = Pt(9)
                run.font.color.rgb = RGBColor(0x4B, 0x55, 0x63)
                paragraph.paragraph_format.space_after = Pt(2)
            for bullet in role.bullets:
                _docx_bullet(document, _clean(bullet))

    if resume.education:
        _docx_section(document, "Education")
        for item in resume.education:
            paragraph = document.add_paragraph()
            run = paragraph.add_run(_clean(item.degree) or "Degree")
            run.bold = True
            paragraph.paragraph_format.space_before = Pt(5)
            paragraph.paragraph_format.space_after = Pt(0)
            meta = " · ".join(part for part in [_clean(item.institution), _clean(item.dates)] if part)
            if meta:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(meta)
                run.font.size = Pt(9)
                run.italic = True
                run.font.color.rgb = RGBColor(0x4B, 0x55, 0x63)

    if resume.projects:
        _docx_section(document, "Projects")
        for project in resume.projects:
            if project.name:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(_clean(project.name))
                run.bold = True
                paragraph.paragraph_format.space_before = Pt(5)
                paragraph.paragraph_format.space_after = Pt(0)
            for bullet in project.bullets:
                _docx_bullet(document, _clean(bullet))

    if resume.certifications:
        _docx_section(document, "Certifications")
        for certification in resume.certifications:
            _docx_bullet(document, _clean(certification))

    document.core_properties.title = f"{resume.name} — Resume".strip(" —")
    document.core_properties.author = resume.name or "Resume"

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# TXT
# --------------------------------------------------------------------------- #

def build_txt(resume: CustomizedResume) -> str:
    lines: list[str] = []
    if resume.name:
        lines.append(_clean(resume.name).upper())
    contact = _contact_line(resume.contact)
    if contact:
        lines.append(contact)
    lines.append("")

    def add_section(title: str) -> None:
        lines.extend([title.upper(), "-" * 60])

    if resume.summary:
        add_section("Professional Summary")
        lines.extend([_clean(resume.summary), ""])

    if resume.skills:
        add_section("Skills")
        lines.extend([f"- {skill}" for skill in resume.skills])
        lines.append("")

    if resume.experience:
        add_section("Experience")
        for role in resume.experience:
            heading = " | ".join(part for part in [_clean(role.title), _clean(role.company)] if part)
            if heading:
                lines.append(heading)
            if role.dates:
                lines.append(_clean(role.dates))
            lines.extend([f"- {_clean(bullet)}" for bullet in role.bullets])
            lines.append("")

    if resume.education:
        add_section("Education")
        for item in resume.education:
            lines.append(_clean(item.degree) or "Degree")
            meta = " | ".join(part for part in [_clean(item.institution), _clean(item.dates)] if part)
            if meta:
                lines.append(meta)
            lines.append("")

    if resume.projects:
        add_section("Projects")
        for project in resume.projects:
            if project.name:
                lines.append(_clean(project.name))
            lines.extend([f"- {_clean(bullet)}" for bullet in project.bullets])
            lines.append("")

    if resume.certifications:
        add_section("Certifications")
        lines.extend([f"- {_clean(cert)}" for cert in resume.certifications])
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def export_resume(
    resume: CustomizedResume, export_format: ExportFormat
) -> tuple[bytes, str, str]:
    """Return (file bytes, media type, download filename)."""
    if export_format == "pdf":
        return build_pdf(resume), "application/pdf", _safe_filename(resume, "pdf")
    if export_format == "docx":
        return (
            build_docx(resume),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            _safe_filename(resume, "docx"),
        )
    return build_txt(resume).encode("utf-8"), "text/plain; charset=utf-8", _safe_filename(resume, "txt")
