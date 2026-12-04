"use client";

import { MIN_JD_CHARS } from "@/lib/format";

interface JDInputProps {
  value: string;
  onChange: (value: string) => void;
  onUseSample: () => void;
  disabled?: boolean;
}

export function JDInput({ value, onChange, onUseSample, disabled }: JDInputProps) {
  const count = value.trim().length;
  const isValid = count >= MIN_JD_CHARS;
  const remaining = Math.max(0, MIN_JD_CHARS - count);

  return (
    <section aria-labelledby="jd-heading" className="flex h-full flex-col">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-x-4 gap-y-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-[10px] font-semibold tabular-nums tracking-[0.18em] text-accent">
              01
            </span>
            <h2 id="jd-heading" className="text-sm font-semibold tracking-tight text-ink">
              The job
            </h2>
          </div>
          <p className="mt-1 text-xs text-ink-muted">Paste the full description — details help.</p>
        </div>
        <button
          type="button"
          onClick={onUseSample}
          disabled={disabled}
          className="shrink-0 rounded-full border border-line bg-cream px-3 py-1.5 text-[11px] font-medium text-ink-soft transition-colors hover:border-ink-faint hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"
        >
          Use sample JD
        </button>
      </div>

      <div className="group relative flex-1 rounded-2xl border border-line bg-cream transition-all duration-200 focus-within:border-ink-faint focus-within:ring-4 focus-within:ring-ink/5">
        <label htmlFor="job-description" className="sr-only">
          Job description
        </label>
        <textarea
          id="job-description"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          disabled={disabled}
          spellCheck
          aria-invalid={value.length > 0 && !isValid}
          aria-describedby="jd-count"
          placeholder="Paste the job description here. Include responsibilities, requirements, and nice-to-haves — the more context, the sharper the edit."
          className="min-h-[260px] w-full resize-y bg-transparent px-5 py-4 text-[13.5px] leading-relaxed text-ink outline-none placeholder:text-ink-faint/80 disabled:cursor-not-allowed sm:min-h-[300px]"
        />
      </div>

      <div
        id="jd-count"
        className="mt-2.5 flex items-center justify-between gap-3 text-[11px]"
        aria-live="polite"
      >
        <span className={isValid ? "text-ink-faint" : "text-accent"}>
          {value.length === 0
            ? `At least ${MIN_JD_CHARS} characters required`
            : isValid
              ? "Looks good"
              : `${remaining} more character${remaining === 1 ? "" : "s"} needed`}
        </span>
        <span className="tabular-nums text-ink-faint">{count.toLocaleString()} chars</span>
      </div>
    </section>
  );
}
