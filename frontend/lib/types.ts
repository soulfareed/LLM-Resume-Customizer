export type SectionName = "summary" | "skills" | "experience";

export const SECTION_OPTIONS: {
  id: SectionName;
  label: string;
  description: string;
}[] = [
  { id: "summary", label: "Summary", description: "Reposition your opening" },
  { id: "skills", label: "Skills", description: "Lead with JD matches" },
  { id: "experience", label: "Experience", description: "Reorder & sharpen bullets" },
];

export interface ExperienceItem {
  title: string;
  company: string;
  dates: string;
  bullets: string[];
}

export interface EducationItem {
  degree: string;
  institution: string;
  dates: string;
}

export interface ProjectItem {
  name: string;
  bullets: string[];
}

export interface ResumeData {
  name: string;
  contact: string;
  summary: string;
  skills: string[];
  experience: ExperienceItem[];
  education: EducationItem[];
  projects: ProjectItem[];
  certifications: string[];
}

export interface CustomizeResult {
  customized_resume: ResumeData;
  matched_skills: string[];
  missing_keywords: string[];
  changes_summary: string[];
  match_score: number;
  original_summary?: string | null;
  original_skills?: string[] | null;
  original_experience?: ExperienceItem[] | null;
  truncated?: boolean;
  warnings?: string[];
  sections?: SectionName[];
}

export type ExportFormat = "pdf" | "docx" | "txt";

export type TemplateName = "classic" | "modern" | "minimal";

export const TEMPLATE_OPTIONS: {
  id: TemplateName;
  label: string;
  description: string;
}[] = [
  { id: "classic", label: "Classic", description: "Serif, ruled sections" },
  { id: "modern", label: "Modern", description: "Dark header, warm accents" },
  { id: "minimal", label: "Minimal", description: "Centered, quiet spacing" },
];
