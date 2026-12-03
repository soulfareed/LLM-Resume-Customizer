"use client";

import { DownloadIcon } from "@/components/icons";
import type { ExportFormat } from "@/lib/types";

const FORMATS: { id: ExportFormat; label: string }[] = [
  { id: "pdf", label: "PDF" },
  { id: "docx", label: "DOCX" },
  { id: "txt", label: "TXT" },
];

interface DownloadButtonsProps {
  downloading: ExportFormat | null;
  onDownload: (format: ExportFormat) => void;
}

export function DownloadButtons({ downloading, onDownload }: DownloadButtonsProps) {
  return (
    <div className="flex flex-wrap items-center gap-2" aria-label="Download tailored resume">
      {FORMATS.map((format) => {
        const isBusy = downloading === format.id;
        const primary = format.id === "pdf";
        return (
          <button
            key={format.id}
            type="button"
            onClick={() => onDownload(format.id)}
            disabled={downloading !== null}
            aria-busy={isBusy}
            className={`inline-flex items-center gap-2 rounded-full px-4 py-2.5 text-[12px] font-semibold transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-paper disabled:cursor-not-allowed disabled:opacity-60 ${
              primary
                ? "bg-ink text-cream hover:-translate-y-0.5 hover:bg-ink-soft hover:shadow-lift"
                : "border border-line bg-cream text-ink-soft hover:-translate-y-0.5 hover:border-ink-faint hover:text-ink"
            }`}
          >
            {isBusy ? (
              <span className="h-3.5 w-3.5 animate-spin rounded-full border-[1.5px] border-current border-t-transparent" />
            ) : (
              <DownloadIcon className="h-3.5 w-3.5" />
            )}
            {format.label}
          </button>
        );
      })}
    </div>
  );
}
