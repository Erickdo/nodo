import type { Metadata } from "next";
import { SetupState } from "@/components/SetupState";
import { TimeAgo } from "@/components/Meta";
import { api, safe } from "@/lib/api";
import { intervalLabel } from "@/lib/format";
import { SITE } from "@/lib/site";
import { safeUrl } from "@/lib/security";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: "Fuentes y metodología",
  description: "Qué fuentes consultamos, cada cuánto, y cómo seleccionamos y resumimos las noticias.",
  alternates: { canonical: "/fuentes" },
};

export default async function SourcesPage() {
  const [sources, status] = await Promise.all([safe(api.sources()), safe(api.status())]);
  if (!sources || !status) return <SetupState status={null} apiDown />;
  return (
    <div className="container-site max-w-5xl py-10">
      <p className="eyebrow">Transparencia</p>
      <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">Fuentes y metodología</h1>
      <div className="mt-6 space-y-4 text-[15px] leading-relaxed text-muted">
        <p>{SITE.name} recopila automáticamente titulares de medios tecnológicos, fuentes oficiales y comunidades técnicas mediante sus RSS y APIs públicas, respetando sus términos de uso. No publicamos artículos de terceros: mostramos un resumen breve y original y enlazamos siempre a la fuente.</p>
        <p>Las fuentes se revisan {intervalLabel(status.poll_interval_seconds)} (algunas fuentes oficiales con menos frecuencia). No es una transmisión instantánea: cada página indica la hora de la última actualización.</p>
        <p>Cuando varios medios publican el mismo acontecimiento, lo agrupamos en una sola noticia y lo mostramos como confirmado por varias fuentes. {status.ai_mode === "libretranslate" ? "Los titulares y extractos de medios en otros idiomas se traducen automáticamente al español." : status.ai_enabled ? "Los titulares y resúmenes en español se generan con IA a partir del titular y extracto originales, sin añadir datos." : "La traducción está desactivada; se muestran titulares y extractos originales."} Las afirmaciones no confirmadas se marcan como tales.</p>
      </div>
      <div className="mt-10 overflow-x-auto rounded-xl border border-line">
        <table className="w-full text-left text-[13px]">
          <thead className="bg-surface text-[11px] uppercase tracking-wider text-faint">
            <tr><th className="p-3">Fuente</th><th className="p-3">Tipo</th><th className="p-3">Estado</th><th className="p-3">Última consulta correcta</th><th className="p-3 text-right">Noticias</th></tr>
          </thead>
          <tbody className="divide-y divide-line">
            {sources.map((s) => (
              <tr key={s.key}>
                <td className="p-3"><a href={safeUrl(s.homepage) ?? "#"} target="_blank" rel="noopener noreferrer" className="font-medium hover:text-accent">{s.name}</a>{s.is_official && <span className="ml-2 rounded border border-line px-1 text-[10px] text-muted">oficial</span>}</td>
                <td className="p-3 font-mono text-muted">{s.kind.toUpperCase()}</td>
                <td className="p-3">
                  <span className={s.health === "ok" ? "text-signal" : s.health === "failing" ? "text-alert" : "text-faint"}>
                    {{ ok: "Operativa", failing: "Con errores", pending: "Pendiente", disabled: "Desactivada" }[s.health]}
                  </span>
                  {s.health === "disabled" && s.disabled_reason && <span className="block text-[11px] text-faint">{s.disabled_reason}</span>}
                </td>
                <td className="p-3 font-mono text-muted">{s.last_success_at ? <TimeAgo iso={s.last_success_at} /> : "—"}</td>
                <td className="p-3 text-right font-mono">{s.total_items}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
