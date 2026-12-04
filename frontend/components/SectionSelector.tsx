"use client";

import { CheckIcon } from "@/components/icons";
import { SECTION_OPTIONS, type SectionName } from "@/lib/types";

interface SectionSelectorProps {
  selected: SectionName[];
  onToggle: (section: SectionName) => void;
  disabled?: boolean;
}

export function SectionSelector({ selected, onToggle, disabled }: SectionSelectorProps) {
  return (
    <section aria-labelledby="sections-heading">
      <div className="mb-3 flex items-center justify-between gap-3">
        <div>
          <h2 id="sections-heading" className="text-sm font-semibold tracking-tight text-ink">
            What to tailor
          </h2>
          <p className="mt-1 text-xs text-ink-muted">Everything else stays exactly as written.</p>
        </div>
        <span className="rounded-full border border-line bg-cream px-2.5 py-1 text-[10px] font-medium tabular-nums text-ink-muted">
          {selected.length}/3
        </span>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3 min-[900px]:grid-cols-1">
        {SECTION_OPTIONS.map((option) => {
          const isSelected = selected.includes(option.id);
          const isLastSelected = isSelected && selected.length === 1;
          return (
            <button
              key={option.id}
              type="button"
              role="checkbox"
              aria-checked={isSelected}
              onClick={() => onToggle(option.id)}
              disabled={disabled || isLastSelected}
              title={isLastSelected ? "Keep at least one section selected" : undefined}
              className={`group flex items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-paper disabled:cursor-not-allowed ${
                isSelected
                  ? "border-ink/15 bg-cream shadow-sm"
                  : "border-line bg-transparent hover:border-ink-faint/60 hover:bg-cream/60"
              }`}
            >
              <span
                aria-hidden="true"
                className={`grid h-4 w-4 shrink-0 place-items-center rounded-[5px] border transition-all duration-200 ${
                  isSelected
                    ? "border-ink bg-ink text-cream"
                    : "border-ink-faint/70 bg-transparent text-transparent group-hover:border-ink-faint"
                }`}
              >
                <CheckIcon className="h-2.5 w-2.5" />
              </span>
              <span className="min-w-0">
                <span
                  className={`block text-[12px] font-semibold ${
                    isSelected ? "text-ink" : "text-ink-soft"
                  }`}
                >
                  {option.label}
                </span>
                <span className="block truncate text-[10.5px] text-ink-muted">
                  {option.description}
                </span>
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
