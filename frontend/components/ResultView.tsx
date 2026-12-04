"use client";

import { useState } from "react";

import { DiffView } from "@/components/DiffView";
import { DownloadButtons } from "@/components/DownloadButtons";
import { ErrorBanner } from "@/components/ErrorBanner";
import { AlertIcon, CheckIcon, CompareIcon, FileIcon, SparklesIcon } from "@/components/icons";
import { ResumePreview } from "@/components/ResumePreview";
import { ScoreRing } from "@/components/ScoreRing";
import { TemplatePicker } from "@/components/TemplatePicker";
import { scoreBand } from "@/lib/format";
import type { CustomizeResult, ExportFormat, TemplateName } from "@/lib/types";

interface ResultViewProps {
  result: CustomizeResult;
  downloading: ExportFormat | null;
  downloadError: string | null;
  template: TemplateName;
  onTemplateChange: (template: TemplateName) => void;
  onDownload: (format: ExportFormat) => void;
  onDismissDownloadError: () => void;
}

export function ResultView({
  result,
  downloading,
  downloadError,
  template,
  onTemplateChange,
  onDownload,
  onDismissDownloadError,
}: ResultViewProps) {
  const [tab, setTab] = useState<"resume" | "diff">("resume");
  const resume = result.customized_resume;
  const band = scoreBand(result.match_score);
  const originalSummary = result.original_summary ?? "";
  const originalExperience = result.original_experience ?? [];
  const hasOriginal = Boolean(originalSummary.trim() || originalExperience.length);
  const warnings = result.warnings ?? [];

  return (
    <section id="results" className="scroll-mt-24 animate-fade-up">
      <div className="mb-7 flex flex-col gap-5 border-t border-line pt-10 sm:flex-row sm:items-end sm:justify-between">
        <div className="max-w-xl">
          <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-accent">
            <SparklesIcon className="h-3.5 w-3.5" />
            Your tailored resume
          </div>
          <h2 className="mt-2 font-serif text-3xl leading-tight tracking-tight text-ink sm:text-[2.4rem]">
            Ready for a closer look.
          </h2>
          <p className="mt-2 text-[12.5px] leading-relaxed text-ink-muted">
            Same facts, sharper framing. Review the edits, then download in your preferred format.
          </p>
        </div>
        <div className="flex flex-col gap-3 sm:items-end">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-ink-muted">
              Download template
            </span>
            <TemplatePicker
              value={template}
              onChange={onTemplateChange}
              disabled={downloading !== null}
            />
          </div>
          <DownloadButtons downloading={downloading} onDownload={onDownload} />
        </div>
      </div>

      {downloadError && (
        <div className="mb-5">
          <ErrorBanner message={downloadError} onDismiss={onDismissDownloadError} />
        </div>
      )}

      {result.truncated && warnings.length > 0 && (
        <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-3 text-[11.5px] leading-relaxed text-amber-900">
          <AlertIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <div>
            {warnings.map((warning) => (
              <p key={warning}>{warning}</p>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 min-[900px]:grid-cols-[330px_minmax(0,1fr)] min-[900px]:items-start">
        <aside className="space-y-4">
          <div className="relative overflow-hidden rounded-2xl bg-ink p-5 text-cream shadow-card">
            <div className="absolute -right-12 -top-16 h-40 w-40 rounded-full bg-accent/25 blur-3xl" />
            <div className="relative flex items-center justify-between gap-4">
              <div>
                <p className="text-[9.5px] font-semibold uppercase tracking-[0.22em] text-cream/50">
                  Match score
                </p>
                <p className="mt-2 font-serif text-[22px] leading-tight">{band.label}</p>
                <p className="mt-1.5 max-w-[150px] break-words text-[11px] leading-relaxed text-cream/55">
                  {band.note}
                </p>
              </div>
              <ScoreRing score={result.match_score} size={98} />
            </div>
            <div className="relative mt-4 border-t border-cream/10 pt-3">
              <p className="text-[9.5px] leading-relaxed text-cream/50">
                Rubric: keyword coverage 45 · experience relevance 35 · skills overlap 20.
              </p>
            </div>
          </div>

          <div className="rounded-2xl border border-line bg-cream/80 p-5 shadow-card">
            <h3 className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ink-muted">
              Skills matched
            </h3>
            {result.matched_skills.length > 0 ? (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {result.matched_skills.map((skill) => (
                  <span
                    key={skill}
                    className="inline-flex items-center gap-1 rounded-full bg-sage-soft px-2.5 py-1 text-[11px] font-medium text-sage"
                  >
                    <CheckIcon className="h-2.5 w-2.5" />
                    {skill}
                  </span>
                ))}
              </div>
            ) : (
              <p className="mt-2 text-[12px] leading-relaxed text-ink-muted">
                No direct skill matches were found in your resume.
              </p>
            )}

            <div className="mt-5 border-t border-line pt-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ink-muted">
                  Suggested keywords
                </h3>
                <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[9px] font-medium text-amber-800">
                  Only if true
                </span>
              </div>
              {result.missing_keywords.length > 0 ? (
                <>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {result.missing_keywords.map((keyword) => (
                      <span
                        key={keyword}
                        className="rounded-full border border-dashed border-amber-300/80 bg-amber-50/50 px-2.5 py-1 text-[11px] font-medium text-amber-900/80"
                      >
                        {keyword}
                      </span>
                    ))}
                  </div>
                  <p className="mt-3 text-[10.5px] leading-relaxed text-ink-muted">
                    Suggested to add only if they are genuinely true for you. They were not inserted
                    into your resume.
                  </p>
                </>
              ) : (
                <p className="mt-2 text-[12px] leading-relaxed text-ink-muted">
                  No material gaps spotted against this job description.
                </p>
              )}
            </div>
          </div>

          {result.changes_summary.length > 0 && (
            <div className="rounded-2xl border border-line bg-cream/80 p-5 shadow-card">
              <h3 className="text-[11px] font-semibold uppercase tracking-[0.16em] text-ink-muted">
                What we changed
              </h3>
              <ol className="mt-3 space-y-3">
                {result.changes_summary.map((change, index) => (
                  <li key={`${change.slice(0, 24)}-${index}`} className="flex gap-2.5">
                    <span className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full bg-ink/5 text-[9px] font-semibold tabular-nums text-ink-muted">
                      {index + 1}
                    </span>
                    <span className="break-words text-[11.5px] leading-relaxed text-ink-soft">{change}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </aside>

        <div className="overflow-hidden rounded-[22px] border border-line bg-cream shadow-paper">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-cream/90 px-3 py-2.5 sm:px-4">
            <div className="flex items-center gap-1 rounded-full bg-paper/80 p-1">
              <button
                type="button"
                onClick={() => setTab("resume")}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[11px] font-semibold transition-all duration-200 ${
                  tab === "resume"
                    ? "bg-ink text-cream shadow-sm"
                    : "text-ink-muted hover:text-ink"
                }`}
              >
                <FileIcon className="h-3 w-3" />
                Resume
              </button>
              <button
                type="button"
                onClick={() => setTab("diff")}
                disabled={!hasOriginal}
                title={!hasOriginal ? "The original summary wasn't returned for this run." : undefined}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[11px] font-semibold transition-all duration-200 disabled:cursor-not-allowed disabled:opacity-40 ${
                  tab === "diff" ? "bg-ink text-cream shadow-sm" : "text-ink-muted hover:text-ink"
                }`}
              >
                <CompareIcon className="h-3 w-3" />
                Diff
              </button>
            </div>
            <p className="hidden text-[10px] text-ink-faint sm:block">
              {result.sections?.length
                ? `Tailored: ${result.sections
                    .map((section) => section.charAt(0).toUpperCase() + section.slice(1))
                    .join(" · ")}`
                : "Tailored resume"}
            </p>
          </div>

          {tab === "diff" && hasOriginal ? (
            <DiffView
              originalSummary={originalSummary}
              originalExperience={originalExperience}
              tailored={resume}
            />
          ) : (
            <ResumePreview resume={resume} />
          )}
        </div>
      </div>
    </section>
  );
}
