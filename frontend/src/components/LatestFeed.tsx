"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowUp, CircleNotch } from "@phosphor-icons/react/dist/ssr";
import { CLIENT_BASE } from "@/lib/api";
import type { Story } from "@/lib/types";
import { useLive } from "./Live";
import { StoryCard } from "./StoryCard";

/**
 * Feed cronológico. Cuando el servidor anuncia noticias nuevas, se cargan en segundo plano y se
 * ofrece un botón "N noticias nuevas" (sin saltos de diseño mientras se lee). "Cargar más" pagina hacia atrás.
 */
export function LatestFeed({ initial, category, pageSize = 20 }: { initial: Story[]; category?: string; pageSize?: number }) {
  const { newStoriesSignal } = useLive();
  const [items, setItems] = useState<Story[]>(initial);
  const [pending, setPending] = useState<Story[]>([]);
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(initial.length < pageSize);
  const known = useRef(new Set(initial.map((s) => s.id)));
  const qs = category ? `&category=${category}` : "";

  useEffect(() => {
    if (!newStoriesSignal) return;
    (async () => {
      try {
        const r = await fetch(`${CLIENT_BASE}/api/v1/stories?limit=${pageSize}${qs}`, { cache: "no-store" });
        if (!r.ok) return;
        const fresh = ((await r.json()) as Story[]).filter((s) => !known.current.has(s.id));
        if (fresh.length) setPending((p) => [...fresh.filter((f) => !p.some((x) => x.id === f.id)), ...p]);
      } catch { /* reintento en el siguiente aviso */ }
    })();
  }, [newStoriesSignal, pageSize, qs]);

  const reveal = () => {
    pending.forEach((s) => known.current.add(s.id));
    setItems((prev) => [...pending, ...prev]);
    setPending([]);
  };

  const loadMore = useCallback(async () => {
    const last = items[items.length - 1];
    if (!last) return;
    setLoading(true);
    try {
      const r = await fetch(`${CLIENT_BASE}/api/v1/stories?limit=${pageSize}&before=${encodeURIComponent(last.published_at)}${qs}`);
      const more = ((await r.json()) as Story[]).filter((s) => !known.current.has(s.id));
      more.forEach((s) => known.current.add(s.id));
      setItems((prev) => [...prev, ...more]);
      if (more.length < pageSize) setDone(true);
    } finally {
      setLoading(false);
    }
  }, [items, pageSize, qs]);

  if (!items.length) return <p className="py-10 text-center text-muted">Todavía no hay noticias en esta sección.</p>;

  return (
    <div>
      {pending.length > 0 && (
        <button onClick={reveal} className="sticky top-20 z-20 mx-auto mb-2 flex animate-rise items-center gap-2 rounded-full bg-accent px-4 py-2 text-[13px] font-semibold text-white shadow-lg">
          <ArrowUp size={14} weight="bold" /> {pending.length} {pending.length === 1 ? "noticia nueva" : "noticias nuevas"}
        </button>
      )}
      <div className="divide-y divide-line">
        {items.map((s) => <StoryCard key={s.id} story={s} variant="row" />)}
      </div>
      {!done && (
        <button onClick={loadMore} disabled={loading}
          className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl border border-line py-3 text-[14px] font-medium text-muted transition hover:border-accent hover:text-ink disabled:opacity-60">
          {loading && <CircleNotch size={16} className="animate-spin" />} Cargar más noticias
        </button>
      )}
    </div>
  );
}
