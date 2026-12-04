"""Generate download-ready PDF, DOCX and TXT files from a customized resume."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from html import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph as DocxParagraph
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas import TEMPLATE_LABELS, CustomizedResume, ExportFormat, TemplateName

INK = "#111827"
MUTED = "#4B5563"
RULE = "#D1D5DB"
ACCENT = "#B45309"
CREAM = "#FBF9F3"


def _safe_filename(
    resume: CustomizedResume, extension: str, template: TemplateName = "classic"
) -> str:
    stem = re.sub(r"[^A-Za-z0-9]+", "_", resume.name).strip("_")
    label = TEMPLATE_LABELS[template]
    return f"{stem or 'Resume'}_Resume_{label}.{extension}"


def _clean(value: str) -> str:
    return " ".join(value.split())


def _contact_line(contact: str) -> str:
    return "  |  ".join(line.strip() for line in contact.splitlines() if line.strip())


# --------------------------------------------------------------------------- #
# PDF
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class PdfTheme:
    name_font: str
    section_font: str
    bold_font: str
    body_font: str
    italic_font: str
    name_size: float
    body_size: float
    section_size: float
    name_alignment: int
    contact_alignment: int
    section_alignment: int
    name_color: str
    contact_color: str
    section_color: str
    body_color: str
    rule_color: str
    section_rule: bool
    uppercase_headings: bool
    header_band: bool
    header_rule: bool
    section_space_before: int
    body_leading: float
    bullet_leading: float
    bullet_size: float
    bullet_char: str


PDF_THEMES: dict[TemplateName, PdfTheme] = {
    "classic": PdfTheme(
        name_font="Times-Bold",
        section_font="Times-Bold",
        bold_font="Helvetica-Bold",
        body_font="Helvetica",
        italic_font="Helvetica-Oblique",
        name_size=23,
        body_size=9.5,
        section_size=10.5,
        name_alignment=TA_LEFT,
        contact_alignment=TA_LEFT,
        section_alignment=TA_LEFT,
        name_color=INK,
        contact_color=MUTED,
        section_color=INK,
        body_color="#1F2937",
        rule_color=RULE,
        section_rule=True,
        uppercase_headings=True,
        header_band=False,
        header_rule=True,
        section_space_before=11,
        body_leading=13.5,
        bullet_leading=13,
        bullet_size=9.3,
        bullet_char="•",
    ),
    "modern": PdfTheme(
        name_font="Helvetica-Bold",
        section_font="Helvetica-Bold",
        bold_font="Helvetica-Bold",
        body_font="Helvetica",
        italic_font="Helvetica-Oblique",
        name_size=23,
        body_size=9.5,
        section_size=10,
        name_alignment=TA_LEFT,
        contact_alignment=TA_LEFT,
        section_alignment=TA_LEFT,
        name_color=CREAM,
        contact_color="#D8D0C3",
        section_color=ACCENT,
        body_color="#1F2937",
        rule_color="#E7D6C3",
        section_rule=True,
        uppercase_headings=True,
        header_band=True,
        header_rule=False,
        section_space_before=11,
        body_leading=13.5,
        bullet_leading=13,
        bullet_size=9.3,
        bullet_char="•",
    ),
    "minimal": PdfTheme(
        name_font="Times-Roman",
        section_font="Helvetica",
        bold_font="Helvetica-Bold",
        body_font="Helvetica",
        italic_font="Helvetica-Oblique",
        name_size=25,
        body_size=9.8,
        section_size=9.5,
        name_alignment=TA_CENTER,
        contact_alignment=TA_CENTER,
        section_alignment=TA_CENTER,
        name_color=INK,
        contact_color=MUTED,
        section_color="#6B7280",
        body_color="#1F2937",
        rule_color=RULE,
        section_rule=False,
        uppercase_headings=True,
        header_band=False,
        header_rule=False,
        section_space_before=14,
        body_leading=14,
        bullet_leading=13.5,
        bullet_size=9.5,
        bullet_char="–",
    ),
}


def _pdf_styles(theme: PdfTheme) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "name": ParagraphStyle(
            "ResumeName",
            parent=base["Title"],
            fontName=theme.name_font,
            fontSize=theme.name_size,
            leading=theme.name_size + 4,
            alignment=theme.name_alignment,
            textColor=colors.HexColor(theme.name_color),
            spaceAfter=2,
        ),
        "contact": ParagraphStyle(
            "ResumeContact",
            parent=base["Normal"],
            fontName=theme.body_font,
            fontSize=9,
            leading=13,
            alignment=theme.contact_alignment,
            textColor=colors.HexColor(theme.contact_color),
            spaceAfter=4,
        ),
        "section": ParagraphStyle(
            "ResumeSection",
            parent=base["Heading2"],
            fontName=theme.section_font,
            fontSize=theme.section_size,
            leading=theme.section_size + 4,
            alignment=theme.section_alignment,
            textColor=colors.HexColor(theme.section_color),
            spaceBefore=theme.section_space_before,
            spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "ResumeBody",
            parent=base["Normal"],
            fontName=theme.body_font,
            fontSize=theme.body_size,
            leading=theme.body_leading,
            textColor=colors.HexColor(theme.body_color),
            spaceAfter=3,
        ),
        "role": ParagraphStyle(
            "ResumeRole",
            parent=base["Normal"],
            fontName=theme.bold_font,
            fontSize=theme.body_size + 0.5,
            leading=theme.body_leading,
            textColor=colors.HexColor(INK),
            spaceBefore=5,
            spaceAfter=1,
            keepWithNext=True,
        ),
        "meta": ParagraphStyle(
            "ResumeMeta",
            parent=base["Normal"],
            fontName=theme.italic_font,
            fontSize=8.8,
            leading=12,
            textColor=colors.HexColor(MUTED),
            spaceAfter=2,
        ),
        "bullet": ParagraphStyle(
            "ResumeBullet",
            parent=base["Normal"],
            fontName=theme.body_font,
            fontSize=theme.bullet_size,
            leading=theme.bullet_leading,
            textColor=colors.HexColor(theme.body_color),
            leftIndent=12,
            bulletIndent=0,
            spaceAfter=1.5,
        ),
    }


def _pdf_section(
    title: str, styles: dict[str, ParagraphStyle], theme: PdfTheme
) -> list[object]:
    heading = title.upper() if theme.uppercase_headings else title
    flow: list[object] = [Paragraph(heading, styles["section"])]
    if theme.section_rule:
        flow.append(
            HRFlowable(
                width="100%",
                thickness=0.6,
                color=colors.HexColor(theme.rule_color),
                spaceBefore=1,
                spaceAfter=6,
            )
        )
    return flow


def _pdf_header(
    resume: CustomizedResume,
    styles: dict[str, ParagraphStyle],
    theme: PdfTheme,
    content_width: float,
) -> list[object]:
    name = escape(_clean(resume.name)) if resume.name else ""
    contact = escape(_contact_line(resume.contact))

    if theme.header_band:
        cell_flow: list[object] = []
        if name:
            cell_flow.append(Paragraph(name, styles["name"]))
        if contact:
            cell_flow.append(Paragraph(contact, styles["contact"]))
        if not cell_flow:
            return []
        header = Table([[cell_flow]], colWidths=[content_width])
        header.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(INK)),
                    ("LEFTPADDING", (0, 0), (-1, -1), 16),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                    ("TOPPADDING", (0, 0), (-1, -1), 16),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 13),
                ]
            )
        )
        return [header, Spacer(1, 10)]

    flow: list[object] = []
    if name:
        flow.append(Paragraph(name, styles["name"]))
    if contact:
        flow.append(Paragraph(contact, styles["contact"]))
    if theme.header_rule:
        flow.append(
            HRFlowable(
                width="100%",
                thickness=0.6,
                color=colors.HexColor(theme.rule_color),
                spaceBefore=1,
                spaceAfter=8,
            )
        )
    return flow


def _pdf_footer(canvas: Canvas, doc: SimpleDocTemplate) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#9CA3AF"))
    canvas.drawCentredString(LETTER[0] / 2, 0.45 * inch, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(resume: CustomizedResume, template: TemplateName = "classic") -> bytes:
    theme = PDF_THEMES[template]
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"{resume.name} — Resume ({TEMPLATE_LABELS[template]})",
        author=resume.name or "Resume",
    )
    styles = _pdf_styles(theme)
    story: list[object] = _pdf_header(
        resume, styles, theme, LETTER[0] - 1.5 * inch
    )

    if resume.summary:
        story.extend(_pdf_section("Professional Summary", styles, theme))
        story.append(Paragraph(escape(_clean(resume.summary)), styles["body"]))

    if resume.skills:
        story.extend(_pdf_section("Skills", styles, theme))
        story.append(Paragraph(escape(" · ".join(resume.skills)), styles["body"]))

    if resume.experience:
        story.extend(_pdf_section("Experience", styles, theme))
        for role in resume.experience:
            heading = " — ".join(
                part for part in [_clean(role.title), _clean(role.company)] if part
            )
            if heading:
                story.append(Paragraph(escape(heading), styles["role"]))
            if role.dates:
                story.append(Paragraph(escape(_clean(role.dates)), styles["meta"]))
            for bullet in role.bullets:
                story.append(
                    Paragraph(
                        escape(_clean(bullet)),
                        styles["bullet"],
                        bulletText=theme.bullet_char,
                    )
                )

    if resume.education:
        story.extend(_pdf_section("Education", styles, theme))
        for item in resume.education:
            degree = _clean(item.degree) or "Degree"
            story.append(Paragraph(escape(degree), styles["role"]))
            meta = " · ".join(
                part for part in [_clean(item.institution), _clean(item.dates)] if part
            )
            if meta:
                story.append(Paragraph(escape(meta), styles["meta"]))

    if resume.projects:
        story.extend(_pdf_section("Projects", styles, theme))
        for project in resume.projects:
            if project.name:
                story.append(Paragraph(escape(_clean(project.name)), styles["role"]))
            for bullet in project.bullets:
                story.append(
                    Paragraph(
                        escape(_clean(bullet)),
                        styles["bullet"],
                        bulletText=theme.bullet_char,
                    )
                )

    if resume.certifications:
        story.extend(_pdf_section("Certifications", styles, theme))
        for certification in resume.certifications:
            story.append(
                Paragraph(
                    escape(_clean(certification)),
                    styles["bullet"],
                    bulletText=theme.bullet_char,
                )
            )

    if not story:
        story.append(Spacer(1, 1))
        story.append(Paragraph("This resume is empty.", styles["body"]))

    doc.build(story, onFirstPage=_pdf_footer, onLaterPages=_pdf_footer)
    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# DOCX
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class DocxTheme:
    name_alignment: WD_ALIGN_PARAGRAPH
    contact_alignment: WD_ALIGN_PARAGRAPH
    section_alignment: WD_ALIGN_PARAGRAPH
    name_color: RGBColor
    contact_color: RGBColor
    section_color: RGBColor
    body_color: RGBColor
    name_size: int
    body_size: float
    section_border: bool
    header_band: bool
    uppercase_headings: bool


DOCX_THEMES: dict[TemplateName, DocxTheme] = {
    "classic": DocxTheme(
        name_alignment=WD_ALIGN_PARAGRAPH.LEFT,
        contact_alignment=WD_ALIGN_PARAGRAPH.LEFT,
        section_alignment=WD_ALIGN_PARAGRAPH.LEFT,
        name_color=RGBColor(0x11, 0x18, 0x27),
        contact_color=RGBColor(0x4B, 0x55, 0x63),
        section_color=RGBColor(0x11, 0x18, 0x27),
        body_color=RGBColor(0x1F, 0x29, 0x37),
        name_size=22,
        body_size=10.5,
        section_border=True,
        header_band=False,
        uppercase_headings=True,
    ),
    "modern": DocxTheme(
        name_alignment=WD_ALIGN_PARAGRAPH.LEFT,
        contact_alignment=WD_ALIGN_PARAGRAPH.LEFT,
        section_alignment=WD_ALIGN_PARAGRAPH.LEFT,
        name_color=RGBColor(0xFB, 0xF9, 0xF3),
        contact_color=RGBColor(0xD8, 0xD0, 0xC3),
        section_color=RGBColor(0xB4, 0x53, 0x09),
        body_color=RGBColor(0x1F, 0x29, 0x37),
        name_size=22,
        body_size=10.5,
        section_border=True,
        header_band=True,
        uppercase_headings=True,
    ),
    "minimal": DocxTheme(
        name_alignment=WD_ALIGN_PARAGRAPH.CENTER,
        contact_alignment=WD_ALIGN_PARAGRAPH.CENTER,
        section_alignment=WD_ALIGN_PARAGRAPH.CENTER,
        name_color=RGBColor(0x11, 0x18, 0x27),
        contact_color=RGBColor(0x4B, 0x55, 0x63),
        section_color=RGBColor(0x6B, 0x72, 0x80),
        body_color=RGBColor(0x1F, 0x29, 0x37),
        name_size=24,
        body_size=10.5,
        section_border=False,
        header_band=False,
        uppercase_headings=True,
    ),
}


def _add_bottom_border(paragraph: DocxParagraph, color: str = "D1D5DB") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "4")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    p_pr.append(borders)


def _shade_cell(cell: object, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()  # type: ignore[attr-defined]
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def _docx_section(document: Document, title: str, theme: DocxTheme) -> None:
    paragraph = document.add_paragraph()
    paragraph.paragraph_format.space_before = Pt(10)
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.alignment = theme.section_alignment
    run = paragraph.add_run(title.upper() if theme.uppercase_headings else title)
    run.bold = True
    run.font.size = Pt(10)
    run.font.color.rgb = theme.section_color
    if theme.section_border:
        color = "B45309" if theme.header_band else "D1D5DB"
        _add_bottom_border(paragraph, color)


def _docx_bullet(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(text, style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(1.5)
    paragraph.paragraph_format.left_indent = Inches(0.25)


def _docx_header(resume: CustomizedResume, document: Document, theme: DocxTheme) -> None:
    contact = _contact_line(resume.contact)
    if not resume.name and not contact:
        return

    if theme.header_band:
        table = document.add_table(rows=1, cols=1)
        table.autofit = False
        cell = table.cell(0, 0)
        cell.width = Inches(7.0)
        _shade_cell(cell, "1C1915")

        paragraph = cell.paragraphs[0]
        paragraph.alignment = theme.name_alignment
        if resume.name:
            run = paragraph.add_run(_clean(resume.name))
            run.bold = True
            run.font.size = Pt(theme.name_size)
            run.font.color.rgb = theme.name_color
        if contact:
            contact_paragraph = cell.add_paragraph()
            contact_paragraph.alignment = theme.contact_alignment
            run = contact_paragraph.add_run(contact)
            run.font.size = Pt(9)
            run.font.color.rgb = theme.contact_color
        document.add_paragraph().paragraph_format.space_after = Pt(0)
        return

    paragraph = document.add_paragraph()
    paragraph.alignment = theme.name_alignment
    if resume.name:
        run = paragraph.add_run(_clean(resume.name))
        run.bold = True
        run.font.size = Pt(theme.name_size)
        run.font.color.rgb = theme.name_color
        paragraph.paragraph_format.space_after = Pt(2)

    if contact:
        paragraph = document.add_paragraph()
        paragraph.alignment = theme.contact_alignment
        run = paragraph.add_run(contact)
        run.font.size = Pt(9)
        run.font.color.rgb = theme.contact_color
        paragraph.paragraph_format.space_after = Pt(2)


def build_docx(resume: CustomizedResume, template: TemplateName = "classic") -> bytes:
    theme = DOCX_THEMES[template]
    document = Document()
    section = document.sections[0]
    section.left_margin = section.right_margin = Inches(0.75)
    section.top_margin = section.bottom_margin = Inches(0.65)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(theme.body_size)
    normal.font.color.rgb = theme.body_color

    _docx_header(resume, document, theme)

    if resume.summary:
        _docx_section(document, "Professional Summary", theme)
        document.add_paragraph(_clean(resume.summary))

    if resume.skills:
        _docx_section(document, "Skills", theme)
        document.add_paragraph(" · ".join(resume.skills))

    if resume.experience:
        _docx_section(document, "Experience", theme)
        for role in resume.experience:
            heading = " — ".join(
                part for part in [_clean(role.title), _clean(role.company)] if part
            )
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
        _docx_section(document, "Education", theme)
        for item in resume.education:
            paragraph = document.add_paragraph()
            run = paragraph.add_run(_clean(item.degree) or "Degree")
            run.bold = True
            paragraph.paragraph_format.space_before = Pt(5)
            paragraph.paragraph_format.space_after = Pt(0)
            meta = " · ".join(
                part for part in [_clean(item.institution), _clean(item.dates)] if part
            )
            if meta:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(meta)
                run.font.size = Pt(9)
                run.italic = True
                run.font.color.rgb = RGBColor(0x4B, 0x55, 0x63)

    if resume.projects:
        _docx_section(document, "Projects", theme)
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
        _docx_section(document, "Certifications", theme)
        for certification in resume.certifications:
            _docx_bullet(document, _clean(certification))

    document.core_properties.title = (
        f"{resume.name} — Resume ({TEMPLATE_LABELS[template]})"
    )
    document.core_properties.author = resume.name or "Resume"

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# TXT
# --------------------------------------------------------------------------- #

def build_txt(resume: CustomizedResume, template: TemplateName = "classic") -> str:
    lines: list[str] = []
    if resume.name:
        lines.append(_clean(resume.name).upper())
    contact = _contact_line(resume.contact)
    if contact:
        lines.append(contact)
    lines.append("")

    def add_section(title: str) -> None:
        lines.append(title.upper())
        if template == "classic":
            lines.append("-" * 60)
        elif template == "modern":
            lines.append("=" * 60)
        # Minimal intentionally has no rule: whitespace separates sections.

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
            heading = " | ".join(
                part for part in [_clean(role.title), _clean(role.company)] if part
            )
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
            meta = " | ".join(
                part for part in [_clean(item.institution), _clean(item.dates)] if part
            )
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
    resume: CustomizedResume,
    export_format: ExportFormat,
    template: TemplateName = "classic",
) -> tuple[bytes, str, str]:
    """Return (file bytes, media type, download filename)."""
    if export_format == "pdf":
        return build_pdf(resume, template), "application/pdf", _safe_filename(resume, "pdf", template)
    if export_format == "docx":
        return (
            build_docx(resume, template),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            _safe_filename(resume, "docx", template),
        )
    return (
        build_txt(resume, template).encode("utf-8"),
        "text/plain; charset=utf-8",
        _safe_filename(resume, "txt", template),
    )
