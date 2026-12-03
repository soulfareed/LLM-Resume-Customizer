"use client";

import { useEffect, useState } from "react";

const MESSAGES = [
  "Reading the job description",
  "Mapping your experience to the role",
  "Sharpening the language, keeping the facts",
  "Checking ATS keywords and fit",
];

export function LoadingState() {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setIndex((current) => Math.min(current + 1, MESSAGES.length - 1));
    }, 2_600);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div
      className="animate-fade-up overflow-hidden rounded-2xl border border-line bg-cream px-5 py-4"
      aria-live="polite"
      aria-label="Customizing your resume"
    >
      <div className="flex items-center gap-3">
        <span className="relative grid h-9 w-9 shrink-0 place-items-center">
          <span className="absolute inset-0 animate-ping rounded-full bg-accent/10" />
          <span className="relative grid h-9 w-9 place-items-center rounded-full border border-accent/25 bg-accent-soft">
            <span className="h-2 w-2 animate-soft-pulse rounded-full bg-accent" />
          </span>
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-[12.5px] font-semibold text-ink">{MESSAGES[index]}</p>
          <p className="mt-0.5 text-[11px] text-ink-muted">
            This usually takes 10–20 seconds. Please keep this tab open.
          </p>
        </div>
        <div className="hidden items-center gap-1 sm:flex" aria-hidden="true">
          <span className="h-1 w-1 animate-soft-pulse rounded-full bg-accent [animation-delay:0ms]" />
          <span className="h-1 w-1 animate-soft-pulse rounded-full bg-accent [animation-delay:180ms]" />
          <span className="h-1 w-1 animate-soft-pulse rounded-full bg-accent [animation-delay:360ms]" />
        </div>
      </div>
      <div className="mt-3 h-0.5 overflow-hidden rounded-full bg-line">
        <div className="h-full w-full animate-shimmer bg-[linear-gradient(90deg,transparent,rgba(180,83,9,0.55),transparent)] bg-[length:200%_100%]" />
      </div>
    </div>
  );
}
