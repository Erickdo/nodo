"use client";

import clsx from "clsx";
import { useEffect, useState } from "react";
import { Fire, SealWarning, Stack } from "@phosphor-icons/react/dist/ssr";
import { formatDateTime, relativeTime } from "@/lib/format";
import type { Story, Tier } from "@/lib/types";

/** Muestra fecha absoluta en el primer render y relativa tras hidratar (se actualiza cada minuto). */
export function TimeAgo({ iso, className }: { iso: string | null | undefined; className?: string }) {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    setNow(Date.now());
    const t = setInterval(() => setNow(Date.now()), 60_000);
    return () => clearInterval(t);
  }, []);
  if (!iso) return null;
  return (
    <time dateTime={iso} title={formatDateTime(iso, { withYear: true })} className={className} suppressHydrationWarning>
      {now ? relativeTime(iso, now) : formatDateTime(iso)}
    </time>
  );
}

export function TierBadge({ tier, className }: { tier: Tier; className?: string }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-md px-1.5 py-0.5 font-mono text-[10px] font-semibold tracking-wider",
        tier === 1 && "bg-accent text-white",
        tier === 2 && "border border-accent/60 text-accent",
        tier === 3 && "border border-line text-muted",
        className,
      )}
      title={tier === 1 ? "Máxima importancia internacional" : tier === 2 ? "Importante para el sector" : "Novedad relevante"}
    >
      TOP {tier}
    </span>
  );
}

export function StoryMeta({ story, className, showCategory = true }: { story: Story; className?: string; showCategory?: boolean }) {
  return (
    <div className={clsx("flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[12px] text-muted", className)}>
      {showCategory && (
        <a href={`/categoria/${story.category.slug}`} className="relative z-10 font-medium text-accent hover:underline">
          {story.category.name}
        </a>
      )}
      {story.source && <span className="font-medium text-ink/80">{story.source.name}</span>}
      <TimeAgo iso={story.published_at} className="font-mono text-[11.5px]" />
      {story.source_count > 1 && (
        <span className="inline-flex items-center gap-1" title={`${story.source_count} medios independientes`}>
          <Stack size={13} weight="bold" aria-hidden /> {story.source_count} fuentes
        </span>
      )}
      {story.is_trending && (
        <span className="inline-flex items-center gap-1 text-signal" title="Tema en tendencia">
          <Fire size={13} weight="fill" aria-hidden /> Tendencia
        </span>
      )}
      {story.verification.status === "review" && (
        <span className="inline-flex items-center gap-1 text-alert" title={story.verification.note ?? "Pendiente de confirmación"}>
          <SealWarning size={13} weight="fill" aria-hidden /> Sin confirmar
        </span>
      )}
    </div>
  );
}
