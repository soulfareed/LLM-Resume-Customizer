"use client";

import { useRef, useState, type ChangeEvent, type DragEvent } from "react";

import { CheckIcon, FileIcon, UploadIcon, XIcon } from "@/components/icons";
import { formatBytes } from "@/lib/format";

interface ResumeUploadProps {
  file: File | null;
  onSelect: (file: File) => void;
  onClear: () => void;
  disabled?: boolean;
}

export function ResumeUpload({ file, onSelect, onClear, disabled }: ResumeUploadProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  function openPicker() {
    if (disabled) return;
    inputRef.current?.click();
  }

  function handleInputChange(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0];
    if (selected) onSelect(selected);
    event.target.value = "";
  }

  function handleDrop(event: DragEvent<HTMLButtonElement>) {
    event.preventDefault();
    setIsDragging(false);
    if (disabled) return;
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) onSelect(dropped);
  }

  return (
    <section aria-labelledby="resume-heading">
      <div className="mb-3">
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-semibold tabular-nums tracking-[0.18em] text-accent">02</span>
          <h2 id="resume-heading" className="text-sm font-semibold tracking-tight text-ink">
            Your resume
          </h2>
        </div>
        <p className="mt-1 text-xs text-ink-muted">We extract the text — no sign-up needed.</p>
      </div>

      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        onChange={handleInputChange}
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
      />

      {file ? (
        <div className="animate-fade-in rounded-2xl border border-sage/25 bg-sage-soft/60 p-4">
          <div className="flex items-start gap-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-cream text-sage shadow-sm">
              <FileIcon className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-semibold text-ink" title={file.name}>
                {file.name}
              </p>
              <p className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-ink-muted">
                <span>{formatBytes(file.size)}</span>
                <span className="text-ink-faint">·</span>
                <span className="uppercase">{file.name.split(".").pop()}</span>
                <span className="inline-flex items-center gap-1 text-sage">
                  <CheckIcon className="h-3 w-3" /> Ready
                </span>
              </p>
            </div>
            <button
              type="button"
              onClick={onClear}
              disabled={disabled}
              aria-label="Remove resume"
              className="grid h-7 w-7 place-items-center rounded-full text-ink-muted transition-colors hover:bg-cream hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:opacity-50"
            >
              <XIcon className="h-3.5 w-3.5" />
            </button>
          </div>
          <button
            type="button"
            onClick={openPicker}
            disabled={disabled}
            className="mt-3 text-[11px] font-semibold text-sage underline decoration-sage/30 underline-offset-4 transition-colors hover:decoration-sage disabled:opacity-50"
          >
            Choose a different file
          </button>
        </div>
      ) : (
        <button
          type="button"
          onClick={openPicker}
          onDragEnter={(event) => {
            event.preventDefault();
            setIsDragging(true);
          }}
          onDragOver={(event) => event.preventDefault()}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          disabled={disabled}
          aria-describedby="resume-help"
          className={`group flex w-full flex-col items-center justify-center rounded-2xl border border-dashed px-5 py-8 text-center transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-paper disabled:cursor-not-allowed disabled:opacity-60 ${
            isDragging
              ? "border-accent bg-accent-soft/60 shadow-inner"
              : "border-ink-faint/50 bg-cream/60 hover:border-ink-faint hover:bg-cream"
          }`}
        >
          <span
            className={`mb-3 grid h-11 w-11 place-items-center rounded-full border transition-all duration-200 ${
              isDragging
                ? "border-accent/30 bg-cream text-accent"
                : "border-line bg-cream text-ink-soft group-hover:-translate-y-0.5 group-hover:text-ink"
            }`}
          >
            <UploadIcon className="h-5 w-5" />
          </span>
          <span className="text-[13px] font-semibold text-ink">
            {isDragging ? "Drop it here" : "Drop your resume, or browse"}
          </span>
          <span id="resume-help" className="mt-1 text-[11px] text-ink-muted">
            PDF or DOCX · up to 5 MB
          </span>
        </button>
      )}
    </section>
  );
}
