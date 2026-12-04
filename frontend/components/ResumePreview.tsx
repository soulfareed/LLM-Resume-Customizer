import type { ReactNode } from "react";

import type { ResumeData } from "@/lib/types";

function SectionHeading({ children }: { children: ReactNode }) {
  return (
    <div className="mb-3 mt-7">
      <h3 className="text-[10px] font-semibold uppercase tracking-[0.2em] text-ink-muted">
        {children}
      </h3>
      <div className="mt-2 h-px bg-line" />
    </div>
  );
}

function Bullets({ bullets }: { bullets: string[] }) {
  return (
    <ul className="mt-1.5 space-y-1.5">
      {bullets.map((bullet, index) => (
        <li key={`${bullet.slice(0, 24)}-${index}`} className="relative pl-4 text-[13px] leading-[1.65] text-ink-soft">
          <span
            aria-hidden="true"
            className="absolute left-0 top-[0.62em] h-1 w-1 rounded-full bg-ink-faint"
          />
          {bullet}
        </li>
      ))}
    </ul>
  );
}

export function ResumePreview({ resume }: { resume: ResumeData }) {
  const hasExperience = resume.experience.length > 0;
  const hasEducation = resume.education.length > 0;
  const hasProjects = resume.projects.length > 0;
  const hasCertifications = resume.certifications.length > 0;

  return (
    <article className="break-words bg-[#fffefb] px-6 py-8 text-ink sm:px-10 sm:py-10">
      <header className="border-b border-line pb-5">
        <h2 className="font-serif text-[30px] leading-tight tracking-tight text-ink sm:text-[34px]">
          {resume.name || "Your Name"}
        </h2>
        {resume.contact && (
          <p className="mt-2 whitespace-pre-line text-[11.5px] leading-relaxed tracking-wide text-ink-muted">
            {resume.contact}
          </p>
        )}
      </header>

      {resume.summary && (
        <section>
          <SectionHeading>Profile</SectionHeading>
          <p className="text-[13px] leading-[1.75] text-ink-soft">{resume.summary}</p>
        </section>
      )}

      {resume.skills.length > 0 && (
        <section>
          <SectionHeading>Skills</SectionHeading>
          <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-[12.5px] leading-relaxed text-ink-soft">
            {resume.skills.map((skill, index) => (
              <span key={`${skill}-${index}`} className="inline-flex items-baseline gap-2">
                <span>{skill}</span>
                {index < resume.skills.length - 1 && (
                  <span aria-hidden="true" className="text-ink-faint">
                    ·
                  </span>
                )}
              </span>
            ))}
          </div>
        </section>
      )}

      {hasExperience && (
        <section>
          <SectionHeading>Experience</SectionHeading>
          <div className="space-y-4">
            {resume.experience.map((role, index) => (
              <div key={`${role.company}-${role.title}-${index}`}>
                <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5">
                  <p className="text-[13.5px] font-semibold text-ink">
                    {role.title}
                    {role.company && (
                      <span className="font-normal text-ink-soft"> · {role.company}</span>
                    )}
                  </p>
                  {role.dates && (
                    <p className="shrink-0 text-[10.5px] uppercase tracking-wide tabular-nums text-ink-faint">
                      {role.dates}
                    </p>
                  )}
                </div>
                <Bullets bullets={role.bullets} />
              </div>
            ))}
          </div>
        </section>
      )}

      {hasProjects && (
        <section>
          <SectionHeading>Projects</SectionHeading>
          <div className="space-y-3">
            {resume.projects.map((project, index) => (
              <div key={`${project.name}-${index}`}>
                {project.name && (
                  <p className="text-[13px] font-semibold text-ink">{project.name}</p>
                )}
                <Bullets bullets={project.bullets} />
              </div>
            ))}
          </div>
        </section>
      )}

      {hasEducation && (
        <section>
          <SectionHeading>Education</SectionHeading>
          <div className="space-y-2.5">
            {resume.education.map((item, index) => (
              <div key={`${item.institution}-${item.degree}-${index}`}>
                <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5">
                  <p className="text-[12.5px] font-semibold text-ink">
                    {item.degree || "Degree"}
                    {item.institution && (
                      <span className="font-normal text-ink-soft"> · {item.institution}</span>
                    )}
                  </p>
                  {item.dates && (
                    <p className="text-[10.5px] uppercase tracking-wide tabular-nums text-ink-faint">
                      {item.dates}
                    </p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {hasCertifications && (
        <section>
          <SectionHeading>Certifications</SectionHeading>
          <ul className="space-y-1.5">
            {resume.certifications.map((certification, index) => (
              <li
                key={`${certification}-${index}`}
                className="relative pl-4 text-[12.5px] leading-relaxed text-ink-soft"
              >
                <span
                  aria-hidden="true"
                  className="absolute left-0 top-[0.62em] h-1 w-1 rounded-full bg-ink-faint"
                />
                {certification}
              </li>
            ))}
          </ul>
        </section>
      )}
    </article>
  );
}
