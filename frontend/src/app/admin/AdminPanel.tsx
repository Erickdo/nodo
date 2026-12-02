"use client";

import clsx from "clsx";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  ArrowClockwise, ArrowsClockwise, CheckCircle, CircleNotch, CloudArrowDown, GithubLogo, Key, SignOut,
  WarningCircle,
} from "@phosphor-icons/react/dist/ssr";
import { CLIENT_BASE } from "@/lib/api";
import type { SourceStatus } from "@/lib/types";
import { TimeAgo } from "@/components/Meta";
import { ADMIN_TOKEN_PATTERN } from "@/lib/security";

interface UpdateInfo {
  repo: string;
  branch: string;
  current_version: string;
  latest_version: string | null;
  update_available: boolean;
  changelog: { version: string; date: string | null; changes: string[] }[];
  installed_notes?: { version: string; date: string | null; changes: string[] } | null;
  checked_at: string;
  error: string | null;
  job: Job;
}
interface Job {
  updater_online: boolean;
  status: "idle" | "queued" | "running" | "success" | "failed" | "rolled_back";
  target_version: string | null;
  started_at: string | null;
  finished_at: string | null;
  message: string | null;
}

const TOKEN_KEY = "nodo-admin-token";

async function call<T>(path: string, token: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`${CLIENT_BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: { "X-Admin-Token": token, "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));
    throw Object.assign(new Error(body.detail ?? `Error ${r.status}`), { status: r.status });
  }
  return r.json();
}

export function AdminPanel() {
  const [token, setToken] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [loginError, setLoginError] = useState("");

  useEffect(() => {
    const t = sessionStorage.getItem(TOKEN_KEY);
    if (t && ADMIN_TOKEN_PATTERN.test(t)) setToken(t);
  }, []);

  const login = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError("");
    const value = input.trim();
    if (!ADMIN_TOKEN_PATTERN.test(value)) {
      setLoginError("La clave solo admite letras, números, guion y guion bajo (16 a 128 caracteres).");
      return;
    }
    try {
      await call("/api/v1/admin/verify", value);
      sessionStorage.setItem(TOKEN_KEY, value);
      setToken(value);
    } catch (e) {
      setLoginError((e as { status?: number }).status === 429
        ? "Demasiados intentos fallidos. Espera unos minutos."
        : "Clave incorrecta");
    }
  };

  if (!token) {
    return (
      <form onSubmit={login} className="card mx-auto mt-10 max-w-md p-8">
        <Key size={28} className="text-accent" />
        <h1 className="mt-4 text-2xl font-bold">Administración</h1>
        <p className="mt-2 text-[14px] text-muted">Introduce el ADMIN_TOKEN configurado en el archivo .env del servidor.</p>
        <input type="password" value={input} onChange={(e) => setInput(e.target.value)} autoFocus aria-label="Token de administración"
          maxLength={128} autoComplete="current-password" spellCheck={false}
          className="mt-5 h-11 w-full rounded-lg border border-line bg-bg px-3 font-mono text-[14px] outline-none focus:border-accent" />
        {loginError && <p className="mt-2 text-[13px] text-alert">{loginError}</p>}
        <button className="mt-4 h-11 w-full rounded-lg bg-accent font-semibold text-white">Entrar</button>
      </form>
    );
  }

  const logout = () => { sessionStorage.removeItem(TOKEN_KEY); setToken(null); };
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <p className="eyebrow">Panel</p>
          <h1 className="text-3xl font-bold tracking-tight">Administración</h1>
        </div>
        <button onClick={logout} className="flex items-center gap-2 text-[13px] text-muted hover:text-ink"><SignOut size={16} /> Salir</button>
      </div>
      <Updates token={token} />
      <NewsActions token={token} />
      <Sources token={token} />
    </div>
  );
}

function Updates({ token }: { token: string }) {
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [checking, setChecking] = useState(false);
  const [job, setJob] = useState<Job | null>(null);
  const [lines, setLines] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [apiDown, setApiDown] = useState(false);
  const logBox = useRef<HTMLDivElement>(null);
  const active = job?.status === "queued" || job?.status === "running";

  const check = useCallback(async (force = false) => {
    setChecking(true);
    try {
      const d = await call<UpdateInfo>(`/api/v1/admin/update?force=${force}`, token);
      setInfo(d); setJob(d.job); setError("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setChecking(false);
    }
  }, [token]);

  useEffect(() => { check(); }, [check]);

  // Durante la actualización se consulta el progreso; la API se reinicia en mitad del proceso,
  // así que los fallos temporales se muestran como "reiniciando servicios".
  useEffect(() => {
    if (!active) return;
    const t = setInterval(async () => {
      try {
        const d = await call<{ job: Job; lines: string[] }>(`/api/v1/admin/update/log`, token);
        setApiDown(false); setJob(d.job); setLines(d.lines);
        if (!["queued", "running"].includes(d.job.status)) check(true);
      } catch {
        setApiDown(true);
      }
    }, 2000);
    return () => clearInterval(t);
  }, [active, token, check]);

  useEffect(() => { logBox.current?.scrollTo({ top: logBox.current.scrollHeight }); }, [lines]);

  const apply = async () => {
    if (!info?.latest_version) return;
    if (!confirm(`¿Instalar la versión ${info.latest_version}? El portal estará unos minutos reiniciándose. Se hará una copia de seguridad antes.`)) return;
    try {
      await call("/api/v1/admin/update", token, { method: "POST", body: JSON.stringify({ target_version: info.latest_version }) });
      setLines([]); setJob({ ...(job as Job), status: "queued", message: "En cola" });
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <section className="card p-6" aria-labelledby="upd">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 id="upd" className="flex items-center gap-2 text-lg font-bold"><CloudArrowDown size={22} className="text-accent" /> Actualizaciones</h2>
          {info && (
            <p className="mt-1 flex items-center gap-1.5 text-[13px] text-muted">
              <GithubLogo size={14} /> {info.repo} · rama {info.branch} · comprobado <TimeAgo iso={info.checked_at} />
            </p>
          )}
        </div>
        <button onClick={() => check(true)} disabled={checking || active}
          className="flex items-center gap-2 rounded-lg border border-line px-3 py-2 text-[13px] hover:border-accent disabled:opacity-50">
          <ArrowClockwise size={15} className={checking ? "animate-spin" : ""} /> Buscar actualizaciones
        </button>
      </div>

      {error && <p className="mt-4 rounded-lg bg-alert/10 p-3 text-[13px] text-alert">{error}</p>}

      {info && (
        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-line p-4">
            <p className="eyebrow">Versión instalada</p>
            <p className="mt-1 font-mono text-2xl">v{info.current_version}</p>
          </div>
          <div className={clsx("rounded-xl border p-4", info.update_available ? "border-accent bg-accent/5" : "border-line")}>
            <p className="eyebrow">Última publicada</p>
            <p className="mt-1 font-mono text-2xl">{info.latest_version ? `v${info.latest_version}` : "—"}</p>
            {info.error && <p className="mt-1 text-[12px] text-alert">{info.error}</p>}
            {!info.error && !info.update_available && <p className="mt-1 flex items-center gap-1 text-[12px] text-signal"><CheckCircle size={14} weight="fill" /> Estás al día</p>}
          </div>
        </div>
      )}

      {info?.update_available && info.changelog.length > 0 && (
        <div className="mt-5 rounded-xl border border-line p-4">
          <p className="eyebrow mb-3">Novedades</p>
          {info.changelog.map((v) => (
            <div key={v.version} className="mb-3 last:mb-0">
              <p className="text-[14px] font-semibold">v{v.version} {v.date && <span className="font-normal text-faint">· {v.date}</span>}</p>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-[14px] text-muted">{v.changes.map((c, i) => <li key={i}>{c}</li>)}</ul>
            </div>
          ))}
        </div>
      )}

      {info && !info.job.updater_online && (
        <p className="mt-5 flex gap-2 rounded-lg border border-yellow-500/40 bg-yellow-500/5 p-3 text-[13px] text-muted">
          <WarningCircle size={18} className="shrink-0 text-yellow-500" />
          El servicio de actualización no está en marcha. En el servidor ejecuta: <code className="font-mono text-ink">docker compose up -d updater</code>
        </p>
      )}

      {info?.update_available && !active && (
        <button onClick={apply} disabled={!info.job.updater_online}
          className="mt-5 flex items-center gap-2 rounded-full bg-accent px-6 py-3 font-semibold text-white transition hover:brightness-110 disabled:opacity-50">
          <ArrowsClockwise size={18} weight="bold" /> Actualizar a v{info.latest_version}
        </button>
      )}

      {job && job.status !== "idle" && (
        <div className="mt-5">
          <p className={clsx("flex items-center gap-2 text-[14px] font-semibold",
            job.status === "success" && "text-signal", (job.status === "failed" || job.status === "rolled_back") && "text-alert")}>
            {active && <CircleNotch size={16} className="animate-spin" />}
            {{ queued: "En cola…", running: apiDown ? "Reiniciando servicios… (normal durante la actualización)" : "Actualizando…",
              success: "Actualización completada", failed: "La actualización falló", rolled_back: "Se restauró la versión anterior", idle: "" }[job.status]}
            {job.message && !active && <span className="font-normal text-muted">· {job.message}</span>}
          </p>
          {(lines.length > 0 || active) && (
            <div ref={logBox} className="mt-3 max-h-72 overflow-auto rounded-lg border border-line bg-bg p-3 font-mono text-[12px] leading-relaxed text-muted">
              {lines.map((l, i) => <div key={i} className="whitespace-pre-wrap">{l}</div>)}
              {active && <div className="animate-pulseDot">▍</div>}
            </div>
          )}
          {job.status === "success" && <button onClick={() => location.reload()} className="mt-3 text-[13px] text-accent hover:underline">Recargar el portal</button>}
        </div>
      )}
    </section>
  );
}

function NewsActions({ token }: { token: string }) {
  const [msg, setMsg] = useState("");
  const refresh = async () => {
    try {
      const d = await call<{ message: string }>("/api/v1/admin/refresh", token, { method: "POST" });
      setMsg(d.message);
    } catch (e) { setMsg((e as Error).message); }
  };
  return (
    <section className="card flex flex-wrap items-center justify-between gap-4 p-6">
      <div>
        <h2 className="text-lg font-bold">Noticias</h2>
        <p className="text-[13px] text-muted">Consulta todas las fuentes ahora, sin esperar al siguiente ciclo.</p>
        {msg && <p className="mt-2 text-[13px] text-signal">{msg}</p>}
      </div>
      <button onClick={refresh} className="rounded-lg border border-line px-4 py-2 text-[14px] font-medium hover:border-accent">Actualizar noticias ahora</button>
    </section>
  );
}

function Sources({ token }: { token: string }) {
  const [sources, setSources] = useState<SourceStatus[]>([]);
  const load = useCallback(async () => {
    const r = await fetch(`${CLIENT_BASE}/api/v1/sources`, { cache: "no-store" });
    if (r.ok) setSources(await r.json());
  }, []);
  useEffect(() => { load(); }, [load]);
  const toggle = async (s: SourceStatus) => {
    await call(`/api/v1/admin/sources/${encodeURIComponent(s.key)}`, token, { method: "PATCH", body: JSON.stringify({ enabled: !s.enabled }) });
    load();
  };
  return (
    <section className="card p-6">
      <h2 className="text-lg font-bold">Fuentes</h2>
      <ul className="mt-4 divide-y divide-line">
        {sources.map((s) => (
          <li key={s.key} className="flex items-center justify-between gap-4 py-2.5 text-[14px]">
            <div className="min-w-0">
              <p className="font-medium">{s.name}</p>
              <p className="truncate text-[12px] text-muted">
                {s.health === "failing" ? s.last_error : s.health === "disabled" ? s.disabled_reason : s.last_success_at ? <>OK · <TimeAgo iso={s.last_success_at} /></> : "Pendiente"}
              </p>
            </div>
            <button onClick={() => toggle(s)} role="switch" aria-checked={s.enabled} aria-label={`${s.enabled ? "Desactivar" : "Activar"} ${s.name}`}
              className={clsx("relative h-6 w-11 shrink-0 rounded-full transition", s.enabled ? "bg-accent" : "bg-raised border border-line")}>
              <span className={clsx("absolute top-0.5 h-5 w-5 rounded-full bg-white transition", s.enabled ? "left-[22px]" : "left-0.5")} />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
