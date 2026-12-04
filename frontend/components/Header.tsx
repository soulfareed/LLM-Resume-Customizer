import Link from "next/link";

import { ArrowUpRightIcon, SparkleIcon } from "@/components/icons";

export function Header() {
  return (
    <header className="sticky top-0 z-40 border-b border-line/70 bg-paper/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5 sm:px-8">
        <Link href="/" className="group flex items-center gap-3" aria-label="Tailor home">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-ink text-cream shadow-card transition-transform duration-300 group-hover:-rotate-6">
            <SparkleIcon className="h-4 w-4" />
          </span>
          <span className="flex flex-col">
            <span className="font-serif text-xl leading-none tracking-tight text-ink">Tailor</span>
            <span className="mt-1 text-[9px] font-medium uppercase tracking-[0.24em] text-ink-muted">
              Resume studio
            </span>
          </span>
        </Link>

        <div className="flex items-center gap-2">
          <span className="hidden items-center gap-1.5 rounded-full border border-line bg-cream/70 px-3 py-1.5 text-[11px] font-medium text-ink-soft sm:inline-flex">
            <span className="h-1.5 w-1.5 rounded-full bg-sage" />
            Nothing stored
          </span>
          <Link
            href="#workspace"
            className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full bg-ink px-3.5 py-2 text-xs font-semibold text-cream transition-all duration-200 hover:-translate-y-0.5 hover:bg-ink-soft hover:shadow-lift focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-paper sm:px-4"
          >
            <span className="hidden min-[380px]:inline">Start tailoring</span>
            <span className="min-[380px]:hidden">Start</span>
            <ArrowUpRightIcon className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </header>
  );
}
