"use client";

import { diffWords, pairBullets, type DiffToken } from "@/lib/diff";
import type { ExperienceItem, ResumeData } from "@/lib/types";

function DiffText({ original, updated }: { original: string; updated: string }) {
  const tokens = diffWords(original, updated);

  return (
    <p className="whitespace-pre-wrap break-words text-[13px] leading-[1.75] text-ink-soft">
      {tokens.map((token: DiffToken, index: number) => {
        if (token.kind === "removed") {
          return (
            <del
              key={index}
              className="rounded-sm bg-red-100/80 px-0.5 text-red-800/90 decoration-red-400/60"
            >
              {token.value}
            </del>
          );
        }
        if (token.kind === "added") {
          return (
            <ins
              key={index}
              className="rounded-sm bg-[#e5efdc] px-0.5 text-[#3f5b37] no-underline"
            >
              {token.value}
            </ins>
          );
        }
        return <span key={index}>{token.value}</span>;
      })}
    </p>
  );
}

function LegendDot({ className, label }: { className: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`h-2 w-2 rounded-sm ${className}`} />
      {label}
    </span>
  );
}

interface DiffViewProps {
  originalSummary: string;
  originalExperience: ExperienceItem[];
  tailored: ResumeData;
}

export function DiffView({ originalSummary, originalExperience, tailored }: DiffViewProps) {
  const originalRoles = originalExperience ?? [];
  const tailoredRoles = tailored.experience ?? [];
  const roleCount = Math.max(originalRoles.length, tailoredRoles.length);
  const roles = Array.from({ length: roleCount }, (_, index) => ({
    original: originalRoles[index],
    tailored: tailoredRoles[index],
  }));

  return (
    <div className="bg-[#fffefb] px-6 py-7 sm:px-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <h3 className="font-serif text-xl tracking-tight text-ink">What changed</h3>
          <p className="mt-1 text-[11px] text-ink-muted">
            Word-level comparison against the resume we received.
          </p>
        </div>
        <div className="flex items-center gap-4 text-[10px] font-medium uppercase tracking-wide text-ink-muted">
          <LegendDot className="bg-red-200" label="Removed" />
          <LegendDot className="bg-[#dcead1]" label="Added" />
        </div>
      </div>

      {originalSummary || tailored.summary ? (
        <section className="mb-7">
          <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.18em] text-ink-muted">
            Summary
          </p>
          <div className="rounded-xl border border-line bg-cream/50 p-3.5">
            <DiffText original={originalSummary} updated={tailored.summary ?? ""} />
          </div>
        </section>
      ) : null}

      {roles.length > 0 && (
        <section>
          <p className="mb-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-ink-muted">
            Experience bullets
          </p>
          <div className="space-y-5">
            {roles.map(({ original: originalRole, tailored: tailoredRole }, index) => {
              const pairs = pairBullets(originalRole?.bullets ?? [], tailoredRole?.bullets ?? []);
              const title = tailoredRole?.title || originalRole?.title || "Role";
              const company = tailoredRole?.company || originalRole?.company;

              return (
                <div key={`${title}-${company ?? ""}-${index}`} className="rounded-xl border border-line">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b border-line/70 bg-cream/40 px-3.5 py-2.5">
                    <p className="text-[12.5px] font-semibold text-ink">
                      {title}
                      {company && <span className="font-normal text-ink-muted"> · {company}</span>}
                    </p>
                    {(tailoredRole?.dates || originalRole?.dates) && (
                      <p className="text-[10px] uppercase tracking-wide text-ink-faint">
                        {tailoredRole?.dates || originalRole?.dates}
                      </p>
                    )}
                  </div>
                  <div className="space-y-2 p-3.5">
                    {pairs.length === 0 ? (
                      <p className="text-[12px] text-ink-faint">No bullets were provided for this role.</p>
                    ) : (
                      pairs.map((pair, pairIndex) => {
                        const label = !pair.original
                          ? "Tailored"
                          : !pair.tailored
                            ? "Removed / merged"
                            : null;
                        return (
                          <div
                            key={`${pairIndex}-${pair.tailored?.slice(0, 20) ?? "removed"}`}
                            className="rounded-lg border border-line/60 bg-white/60 px-3 py-2"
                          >
                            {label && (
                              <span className="mb-1 block text-[9px] font-semibold uppercase tracking-[0.15em] text-ink-faint">
                                {label}
                              </span>
                            )}
                            <DiffText original={pair.original ?? ""} updated={pair.tailored ?? ""} />
                          </div>
                        );
                      })
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
