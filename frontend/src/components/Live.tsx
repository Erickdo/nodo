"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { Lightning, X } from "@phosphor-icons/react/dist/ssr";
import { CLIENT_BASE } from "@/lib/api";
import { intervalLabel, relativeTime } from "@/lib/format";
import type { PlatformStatus } from "@/lib/types";

type Conn = "connecting" | "open" | "polling";
interface Toast { id: number; slug: string; title: string; source?: string | null }
interface LiveCtx {
  conn: Conn;
  status: PlatformStatus | null;
  newStoriesSignal: number; // se incrementa cuando el servidor anuncia noticias nuevas
}

const Ctx = createContext<LiveCtx>({ conn: "connecting", status: null, newStoriesSignal: 0 });
export const useLive = () => useContext(Ctx);

/**
 * Una sola conexión SSE por pestaña. Eventos del worker:
 *  new_stories → avisa al feed; top_updated / summaries_ready → refresca los datos del servidor;
 *  breaking → notificación visual; status → hora de la última revisión de fuentes.
 * Si SSE no está disponible, cae a sondeo cada 60 s.
 */
export function LiveProvider({ initialStatus, children }: { initialStatus: PlatformStatus | null; children: React.ReactNode }) {
  const router = useRouter();
  const [conn, setConn] = useState<Conn>("connecting");
  const [status, setStatus] = useState<PlatformStatus | null>(initialStatus);
  const [signal, setSignal] = useState(0);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const refreshTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const softRefresh = useCallback(() => {
    clearTimeout(refreshTimer.current);
    refreshTimer.current = setTimeout(() => router.refresh(), 1500);
  }, [router]);

  const loadStatus = useCallback(async () => {
    try {
      const r = await fetch(`${CLIENT_BASE}/api/v1/status`, { cache: "no-store" });
      if (r.ok) setStatus(await r.json());
    } catch { /* sin red: se reintenta en el siguiente evento */ }
  }, []);

  useEffect(() => {
    let es: EventSource | null = null;
    let poll: ReturnType<typeof setInterval> | undefined;
    let failures = 0;

    const startPolling = () => {
      setConn("polling");
      poll ??= setInterval(() => { loadStatus(); softRefresh(); setSignal((n) => n + 1); }, 60_000);
    };

    const connect = () => {
      es = new EventSource(`${CLIENT_BASE}/api/v1/stream`);
      es.addEventListener("hello", () => { failures = 0; setConn("open"); });
      es.addEventListener("new_stories", () => { setSignal((n) => n + 1); softRefresh(); });
      es.addEventListener("top_updated", softRefresh);
      es.addEventListener("summaries_ready", softRefresh);
      es.addEventListener("status", () => loadStatus());
      es.addEventListener("breaking", (e) => {
        const d = JSON.parse((e as MessageEvent).data);
        const t: Toast = { id: Date.now(), slug: d.slug, title: d.title, source: d.source };
        setToasts((prev) => [t, ...prev].slice(0, 3));
        setTimeout(() => setToasts((prev) => prev.filter((x) => x.id !== t.id)), 15_000);
      });
      es.onerror = () => {
        failures += 1;
        if (failures >= 3) { es?.close(); startPolling(); } else setConn("connecting");
      };
    };
    connect();
    return () => { es?.close(); if (poll) clearInterval(poll); };
  }, [loadStatus, softRefresh]);

  return (
    <Ctx.Provider value={{ conn, status, newStoriesSignal: signal }}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[min(380px,calc(100vw-2rem))] flex-col gap-2" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className="pointer-events-auto animate-rise rounded-xl border border-alert/40 bg-surface/95 p-3 shadow-2xl backdrop-blur">
            <div className="flex items-start gap-3">
              <Lightning size={18} weight="fill" className="mt-0.5 shrink-0 text-alert" aria-hidden />
              <div className="min-w-0 flex-1">
                <p className="font-mono text-[10px] font-bold tracking-wider text-alert">ÚLTIMA HORA{t.source ? ` · ${t.source}` : ""}</p>
                <Link href={`/noticia/${t.slug}`} className="mt-0.5 block text-[14px] font-semibold leading-snug hover:text-accent">{t.title}</Link>
              </div>
              <button onClick={() => setToasts((p) => p.filter((x) => x.id !== t.id))} aria-label="Cerrar" className="text-muted hover:text-ink">
                <X size={14} />
              </button>
            </div>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

/** Indicador honesto: revisión periódica, con hora de la última actualización. */
export function LiveStatus({ compact = false }: { compact?: boolean }) {
  const { conn, status } = useLive();
  const [, tick] = useState(0);
  useEffect(() => { const t = setInterval(() => tick((n) => n + 1), 30_000); return () => clearInterval(t); }, []);
  const last = status?.last_update;
  const dot = conn === "open" ? "bg-signal" : conn === "polling" ? "bg-yellow-400" : "bg-faint";
  const label = last ? `Actualizado ${relativeTime(last)}` : "Esperando la primera actualización";
  return (
    <span
      className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-line px-2.5 py-1 font-mono text-[10.5px] text-muted"
      title={`Las fuentes se revisan automáticamente ${status ? intervalLabel(status.poll_interval_seconds) : ""}. ${
        conn === "open" ? "Conexión en vivo activa: los cambios aparecen sin recargar." : conn === "polling" ? "Comprobando cambios cada minuto." : "Conectando…"}`}
      suppressHydrationWarning
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot} ${conn === "open" ? "animate-pulseDot" : ""}`} />
      {compact ? (last ? relativeTime(last).replace("hace ", "") : "—") : label}
    </span>
  );
}
