import Link from "next/link";
import { SITE } from "@/lib/site";

/** Marca del portal: un nodo central conectado a cuatro fuentes — información que converge. */
export function NodoMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true" fill="none">
      <g stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" className="text-accent">
        <path d="M16 16 L6 6 M16 16 L26 6 M16 16 L6 26 M16 16 L26 26" opacity=".55" />
      </g>
      <circle cx="6" cy="6" r="2.4" className="fill-ink" />
      <circle cx="26" cy="6" r="2.4" className="fill-ink" />
      <circle cx="6" cy="26" r="2.4" className="fill-ink" />
      <circle cx="26" cy="26" r="2.4" className="fill-ink" />
      <circle cx="16" cy="16" r="6" className="fill-accent" />
      <circle cx="16" cy="16" r="2.2" className="fill-bg" />
    </svg>
  );
}

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="group flex items-center gap-2.5" aria-label={`${SITE.name} — inicio`}>
      <NodoMark className="h-8 w-8 transition-transform duration-500 group-hover:rotate-45" />
      <span className="flex flex-col leading-none">
        <span className="text-[22px] font-black tracking-[0.18em] text-ink">{SITE.name}</span>
        {!compact && (
          <span className="mt-1 hidden font-mono text-[9.5px] uppercase tracking-[0.22em] text-faint sm:block">
            Tech Intelligence
          </span>
        )}
      </span>
    </Link>
  );
}
