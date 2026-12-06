"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ErrorBanner } from "@/components/ErrorBanner";
import { Header } from "@/components/Header";
import { JDInput } from "@/components/JDInput";
import { LoadingState } from "@/components/LoadingState";
import { ResultView } from "@/components/ResultView";
import { ResumeUpload } from "@/components/ResumeUpload";
import { SectionSelector } from "@/components/SectionSelector";
import {
  ArrowRightIcon,
  CheckIcon,
  LockIcon,
  ShieldIcon,
  SparklesIcon,
  TargetIcon,
} from "@/components/icons";
import { ApiError, customizeResume, exportResume } from "@/lib/api";
import { MIN_JD_CHARS, saveBlob, validateResumeFile } from "@/lib/format";
import { SAMPLE_JD } from "@/lib/sample";
import {
  SECTION_OPTIONS,
  type CustomizeResult,
  type ExportFormat,
  type SectionName,
  type TemplateName,
} from "@/lib/types";

const TRUST_POINTS = [
  {
    icon: ShieldIcon,
    title: "Only your facts",
    detail: "No invented roles, dates, or metrics.",
  },
  {
    icon: TargetIcon,
    title: "ATS-aware",
    detail: "Mirrors the JD without sounding robotic.",
  },
  {
    icon: LockIcon,
    title: "No account",
    detail: "Your file is never stored.",
  },
];

export default function HomePage() {
  const [jobDescription, setJobDescription] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [sections, setSections] = useState<SectionName[]>(
    SECTION_OPTIONS.map((option) => option.id),
  );
  const [result, setResult] = useState<CustomizeResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState<ExportFormat | null>(null);
  const [template, setTemplate] = useState<TemplateName>("classic");
  const [error, setError] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const jdIsValid = jobDescription.trim().length >= MIN_JD_CHARS;
  const canSubmit = jdIsValid && file !== null && sections.length > 0 && !loading;

  const handleFileSelect = useCallback((selected: File) => {
    const validationError = validateResumeFile(selected);
    if (validationError) {
      setError(validationError);
      return;
    }
    setFile(selected);
    setError(null);
  }, []);

  const handleClearFile = useCallback(() => {
    setFile(null);
  }, []);

  const handleToggleSection = useCallback((section: SectionName) => {
    setSections((current) => {
      if (current.includes(section)) {
        if (current.length === 1) return current;
        return current.filter((item) => item !== section);
      }
      const next = [...current, section];
      return SECTION_OPTIONS.map((option) => option.id).filter((id) => next.includes(id));
    });
  }, []);

  const handleUseSample = useCallback(() => {
    setJobDescription(SAMPLE_JD);
  }, []);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!file) {
      setError("Please upload your resume before customizing.");
      return;
    }
    if (!jdIsValid) {
      setError(`Please paste a job description with at least ${MIN_JD_CHARS} characters.`);
      return;
    }
    if (sections.length === 0) {
      setError("Select at least one section to customize.");
      return;
    }

    setLoading(true);
    setError(null);
    setDownloadError(null);
    try {
      const tailored = await customizeResume({
        jobDescription,
        file,
        sections,
      });
      setResult(tailored);
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Something unexpected happened. Please try again.",
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDownload = async (format: ExportFormat) => {
    if (!result) return;
    setDownloading(format);
    setDownloadError(null);
    try {
      const { blob, filename } = await exportResume(
        result.customized_resume,
        format,
        template,
      );
      saveBlob(blob, filename);
    } catch (caught) {
      setDownloadError(
        caught instanceof ApiError
          ? caught.message
          : "We couldn't generate that download. Please try again.",
      );
    } finally {
      setDownloading(null);
    }
  };

  useEffect(() => {
    if (!error) return;
    const workspace = document.getElementById("workspace");
    if (!workspace) return;
    const top = workspace.getBoundingClientRect().top + window.scrollY - 88;
    const isAlreadyVisible = workspace.getBoundingClientRect().top >= 0;
    if (!isAlreadyVisible) {
      window.scrollTo({ top, behavior: "smooth" });
    }
  }, [error]);

  useEffect(() => {
    if (!result) return;
    const timer = window.setTimeout(() => {
      const section = document.getElementById("results");
      if (!section) return;
      const top = section.getBoundingClientRect().top + window.scrollY - 88;
      window.scrollTo({ top, behavior: "smooth" });
    }, 150);
    return () => window.clearTimeout(timer);
  }, [result]);

  return (
    <div className="relative z-10 min-h-screen">
      <Header />

      <main className="mx-auto max-w-6xl px-5 sm:px-8">
        <section className="pb-10 pt-12 sm:pb-14 sm:pt-16">
          <div className="grid grid-cols-1 items-end gap-10 lg:grid-cols-[1.45fr_0.85fr]">
            <div>
              <div className="flex items-center gap-3">
                <span className="h-px w-8 bg-accent/50" />
                <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-accent">
                  AI resume customizer
                </p>
              </div>
              <h1 className="mt-4 max-w-3xl text-balance font-serif text-[2.65rem] leading-[0.98] tracking-[-0.02em] text-ink sm:text-[3.8rem] lg:text-[4.15rem]">
                A sharper resume for
                <span className="italic text-accent"> the role in front of you.</span>
              </h1>
              <p className="mt-5 max-w-xl text-pretty text-[13.5px] leading-relaxed text-ink-soft sm:text-sm">
                Paste the job description, upload your resume, and get an honest, ATS-aware edit in
                seconds. We reorder and rephrase what is already there — never invent experience.
              </p>
            </div>

            <div className="relative hidden overflow-hidden rounded-2xl border border-line bg-cream/70 p-5 shadow-card lg:block">
              <div className="absolute -right-10 -top-10 h-28 w-28 rounded-full bg-accent/10 blur-2xl" />
              <div className="relative">
                <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-ink-muted">
                  <SparklesIcon className="h-3.5 w-3.5 text-accent" />
                  Built on one rule
                </div>
                <p className="mt-3 font-serif text-[26px] leading-snug tracking-tight text-ink">
                  If it isn&apos;t true,
                  <br />
                  it doesn&apos;t go in.
                </p>
                <div className="mt-4 space-y-2.5 border-t border-line pt-4">
                  {["No fabricated employers or dates", "No invented metrics or skills", "No keyword stuffing"].map(
                    (item) => (
                      <div key={item} className="flex items-center gap-2 text-[11.5px] text-ink-soft">
                        <span className="grid h-4 w-4 place-items-center rounded-full bg-sage-soft text-sage">
                          <CheckIcon className="h-2.5 w-2.5" />
                        </span>
                        {item}
                      </div>
                    ),
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="workspace" className="scroll-mt-20">
          <form
            onSubmit={handleSubmit}
            className="rounded-[26px] border border-line bg-cream/55 p-1.5 shadow-card backdrop-blur-sm"
          >
            <div className="rounded-[20px] border border-line/70 bg-cream p-5 sm:p-7">
              {error && (
                <div className="mb-5">
                  <ErrorBanner message={error} onDismiss={() => setError(null)} />
                </div>
              )}

              <div className="grid grid-cols-1 gap-7 min-[900px]:grid-cols-[1.2fr_0.8fr] min-[900px]:gap-8">
                <JDInput
                  value={jobDescription}
                  onChange={setJobDescription}
                  onUseSample={handleUseSample}
                  disabled={loading}
                />
                <div className="flex min-w-0 flex-col gap-6">
                  <ResumeUpload
                    file={file}
                    onSelect={handleFileSelect}
                    onClear={handleClearFile}
                    disabled={loading}
                  />
                  <SectionSelector
                    selected={sections}
                    onToggle={handleToggleSection}
                    disabled={loading}
                  />
                </div>
              </div>

              <div className="mt-6 flex flex-col-reverse gap-4 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-2 text-[10.5px] text-ink-muted">
                  <LockIcon className="h-3.5 w-3.5 text-ink-faint" />
                  Processed for this request only. Nothing is stored.
                </div>
                <button
                  type="submit"
                  disabled={!canSubmit}
                  className="group inline-flex w-full items-center justify-center gap-2 rounded-full bg-ink px-6 py-3 text-[12.5px] font-semibold text-cream shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:bg-ink-soft hover:shadow-lift focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-cream disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:translate-y-0 disabled:hover:shadow-card sm:w-auto"
                >
                  {loading ? (
                    <>
                      <span className="h-3.5 w-3.5 animate-spin rounded-full border-[1.5px] border-cream/40 border-t-cream" />
                      Tailoring your resume…
                    </>
                  ) : (
                    <>
                      {result ? "Re-tailor resume" : "Customize resume"}
                      <ArrowRightIcon className="h-3.5 w-3.5 transition-transform duration-200 group-hover:translate-x-0.5" />
                    </>
                  )}
                </button>
              </div>
            </div>
          </form>

          {loading && (
            <div className="mt-4">
              <LoadingState />
            </div>
          )}

          {!loading && !result && (
            <div className="mt-5 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
              {TRUST_POINTS.map(({ icon: Icon, title, detail }) => (
                <div
                  key={title}
                  className="flex items-start gap-2.5 rounded-xl border border-transparent px-1 py-2 sm:border-line/70 sm:bg-cream/40 sm:px-3.5"
                >
                  <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-cream text-ink-muted shadow-sm">
                    <Icon className="h-3.5 w-3.5" />
                  </span>
                  <div>
                    <p className="text-[11.5px] font-semibold text-ink">{title}</p>
                    <p className="mt-0.5 text-[10.5px] leading-relaxed text-ink-muted">{detail}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {result && (
          <div className="mt-14 scroll-mt-20 sm:mt-16">
            <ResultView
              result={result}
              downloading={downloading}
              downloadError={downloadError}
              template={template}
              onTemplateChange={setTemplate}
              onDownload={handleDownload}
              onDismissDownloadError={() => setDownloadError(null)}
            />
          </div>
        )}
      </main>

      <footer className="mx-auto mt-20 max-w-6xl border-t border-line px-5 py-8 sm:px-8">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2.5">
            <span className="grid h-6 w-6 place-items-center rounded-lg bg-ink text-cream">
              <SparklesIcon className="h-3 w-3" />
            </span>
            <span className="font-serif text-sm tracking-tight text-ink">Tailor</span>
            <span className="text-[10px] text-ink-faint">Next.js · FastAPI · AI</span>
          </div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[10.5px] text-ink-muted">
            <p>Built for honest applications. Your resume is not retained.</p>
            <span aria-hidden="true" className="hidden text-ink-faint sm:inline">
              ·
            </span>
            <p>
              Made with{" "}
              <span aria-hidden="true" className="text-red-500">
                ♥
              </span>
              <span className="sr-only"> love</span> by Fareed
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
