import { CheckCircle, CircleDashed, WarningCircle, XCircle } from "@phosphor-icons/react/dist/ssr";
import { SITE } from "@/lib/site";
import type { PlatformStatus, SourceStatus } from "@/lib/types";
import { NodoMark } from "./Brand";

/** Se muestra cuando aún no hay noticias reales: nunca se simulan noticias. */
export function SetupState({ status, sources, apiDown = false }: {
  status: PlatformStatus | null; sources?: SourceStatus[]; apiDown?: boolean;
}) {
  return (
    <section className="container-site py-16">
      <div className="card relative overflow-hidden p-8 sm:p-12">
        <div className="pointer-events-none absolute inset-0 grid-bg opacity-60 [mask-image:radial-gradient(circle_at_top_right,black,transparent_70%)]" />
        <div className="relative max-w-2xl">
          <NodoMark className="h-12 w-12" />
          <p className="eyebrow mt-6">Estado de configuración</p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">
            {apiDown ? "El motor de noticias no responde" : `${SITE.name} está preparando su primera edición`}
          </h1>
          <p className="mt-4 text-[16px] leading-relaxed text-muted">
            {apiDown
              ? "La web no puede conectar con la API. Comprueba que los servicios api, worker, db y redis están en marcha (docker compose ps) y revisa los logs."
              : "Aún no se ha recopilado ninguna noticia. El worker consulta las fuentes conectadas de forma automática; las primeras noticias aparecerán aquí en cuanto termine el primer ciclo. No mostramos contenido de ejemplo."}
          </p>
          {status && (
            <dl className="mt-6 grid grid-cols-3 gap-4 font-mono text-[12px]">
              <div><dt className="text-faint">Fuentes activas</dt><dd className="text-xl text-ink">{status.sources_enabled}</dd></div>
              <div><dt className="text-faint">Con errores</dt><dd className="text-xl text-ink">{status.sources_failing}</dd></div>
              <div><dt className="text-faint">IA</dt><dd className="text-xl text-ink">{status.ai_enabled ? "Activa" : "Desactivada"}</dd></div>
            </dl>
          )}
        </div>
        {sources && sources.length > 0 && (
          <ul className="relative mt-10 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {sources.map((s) => (
              <li key={s.key} className="flex items-start gap-2.5 rounded-lg border border-line bg-bg/60 p-3 text-[13px]">
                {s.health === "ok" ? <CheckCircle size={18} weight="fill" className="text-signal" /> :
                  s.health === "failing" ? <WarningCircle size={18} weight="fill" className="text-alert" /> :
                  s.health === "disabled" ? <XCircle size={18} className="text-faint" /> :
                  <CircleDashed size={18} className="text-muted" />}
                <div className="min-w-0">
                  <p className="font-medium">{s.name}</p>
                  <p className="truncate text-[12px] text-muted">
                    {s.health === "disabled" ? s.disabled_reason : s.health === "failing" ? s.last_error : s.health === "ok" ? "Conectada" : "Pendiente del primer ciclo"}
                  </p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
