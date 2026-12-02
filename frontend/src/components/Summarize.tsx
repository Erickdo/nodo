"use client";

import { useEffect, useState } from "react";
import { CircleNotch, Sparkle } from "@phosphor-icons/react/dist/ssr";
import { CLIENT_BASE } from "@/lib/api";
import type { StoryDetail } from "@/lib/types";

/** Si la noticia aún no tiene resumen en español, se pide al momento (resumen bajo demanda). */
export function SummarizeNow({ slug, aiEnabled }: { slug: string; aiEnabled: boolean }) {
  const [state, setState] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [data, setData] = useState<StoryDetail | null>(null);

  useEffect(() => {
    if (!aiEnabled) return;
    setState("loading");
    fetch(`${CLIENT_BASE}/api/v1/stories/${encodeURIComponent(slug)}/summarize`, { method: "POST" })
      .then(async (r) => {
        if (!r.ok) throw new Error(String(r.status));
        const d: StoryDetail = await r.json();
        if (!d.summary) throw new Error("vacío");
        setData(d);
        setState("done");
      })
      .catch(() => setState("error"));
  }, [slug, aiEnabled]);

  if (!aiEnabled || state === "error") return null;
  if (state !== "done" || !data) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-dashed border-accent/40 p-4 text-[14px] text-muted">
        <CircleNotch size={16} className="animate-spin text-accent" /> Generando resumen en español…
      </div>
    );
  }
  return (
    <div className="animate-rise rounded-xl border border-accent/30 bg-accent/5 p-5">
      <p className="mb-2 flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-accent">
        <Sparkle size={13} weight="fill" /> Resumen generado ahora
      </p>
      <p className="text-[17px] font-semibold leading-snug">{data.title}</p>
      <p className="mt-2 text-[16px] leading-relaxed text-ink/90">{data.summary}</p>
    </div>
  );
}
