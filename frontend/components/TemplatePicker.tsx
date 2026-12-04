"use client";

import { TEMPLATE_OPTIONS, type TemplateName } from "@/lib/types";

interface TemplatePickerProps {
  value: TemplateName;
  onChange: (template: TemplateName) => void;
  disabled?: boolean;
}

/** Compact segmented control used next to the download buttons. */
export function TemplatePicker({ value, onChange, disabled }: TemplatePickerProps) {
  return (
    <div
      role="group"
      aria-label="Download template"
      className="inline-flex rounded-full border border-line bg-cream p-1"
    >
      {TEMPLATE_OPTIONS.map((option) => {
        const active = value === option.id;
        return (
          <button
            key={option.id}
            type="button"
            onClick={() => onChange(option.id)}
            disabled={disabled}
            aria-pressed={active}
            title={option.description}
            className={`rounded-full px-3 py-1.5 text-[10.5px] font-semibold transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-cream disabled:cursor-not-allowed disabled:opacity-50 ${
              active
                ? "bg-ink text-cream shadow-sm"
                : "text-ink-muted hover:bg-paper hover:text-ink"
            }`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
