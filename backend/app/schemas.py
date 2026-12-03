"""Pydantic models shared by the API, the LLM layer and the exporter."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SectionName = Literal["summary", "skills", "experience"]
ExportFormat = Literal["pdf", "docx", "txt"]
ALL_SECTIONS: tuple[SectionName, ...] = ("summary", "skills", "experience")


class AppModel(BaseModel):
    """Base model that tolerates harmless extra keys from the LLM."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)


class ExperienceItem(AppModel):
    title: str = ""
    company: str = ""
    dates: str = ""
    bullets: list[str] = Field(default_factory=list)

    @field_validator("bullets", mode="before")
    @classmethod
    def clean_bullets(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item).strip() for item in value if str(item).strip()]


class EducationItem(AppModel):
    degree: str = ""
    institution: str = ""
    dates: str = ""


class ProjectItem(AppModel):
    name: str = ""
    bullets: list[str] = Field(default_factory=list)

    @field_validator("bullets", mode="before")
    @classmethod
    def clean_bullets(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item).strip() for item in value if str(item).strip()]


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


class CustomizedResume(AppModel):
    name: str = ""
    contact: str = ""
    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)

    @field_validator("skills", "certifications", mode="before")
    @classmethod
    def clean_string_lists(cls, value: object) -> list[str]:
        return _string_list(value)

    @field_validator("experience", "education", "projects", mode="before")
    @classmethod
    def drop_invalid_items(cls, value: object) -> list[object]:
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, (dict, BaseModel))]


class CustomizeResponse(AppModel):
    customized_resume: CustomizedResume
    matched_skills: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    changes_summary: list[str] = Field(default_factory=list)
    match_score: int = Field(default=0, ge=0, le=100)

    # Optional, but used by the frontend diff view when the model provides it.
    original_resume: CustomizedResume | None = None
    # Metadata for transparent UI feedback.
    truncated: bool = False
    warnings: list[str] = Field(default_factory=list)
    sections: list[SectionName] = Field(default_factory=list)

    @field_validator("matched_skills", "missing_keywords", "changes_summary", "warnings", mode="before")
    @classmethod
    def clean_string_lists(cls, value: object) -> list[str]:
        return _string_list(value)

    @field_validator("match_score", mode="before")
    @classmethod
    def clamp_match_score(cls, value: object) -> int:
        try:
            score = int(float(value))  # handles "85", 85.0 and similar model output
        except (TypeError, ValueError):
            score = 0
        return max(0, min(100, score))


class ExportRequest(AppModel):
    customized_resume: CustomizedResume
    format: ExportFormat
