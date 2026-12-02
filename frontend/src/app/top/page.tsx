import type { Metadata } from "next";
import { Top10 } from "@/components/Sections";
import { SetupState } from "@/components/SetupState";
import { LiveStatus } from "@/components/Live";
import { api, safe } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: "TOP 10 en vivo: las noticias tecnológicas más importantes",
  description: "Las 10 noticias tecnológicas más importantes del mundo ahora mismo, seleccionadas por un algoritmo de relevancia, no por orden de publicación.",
  alternates: { canonical: "/top" },
};

const FACTORS = [
  ["Importancia", "35%", "Impacto del acontecimiento para la industria tecnológica global, valorado por IA y reglas editoriales."],
  ["Confirmación", "25%", "Cuántos medios independientes cubren el mismo hecho. Una exclusiva sin confirmar pesa menos."],
  ["Credibilidad", "20%", "Fiabilidad del medio con mejor reputación que publica la noticia."],
  ["Tendencia", "20%", "Si las empresas o tecnologías mencionadas dominan ahora la cobertura internacional."],
];

export default async function TopPage() {
  const top = await safe(api.top());
  if (!top) return <SetupState status={null} apiDown />;
  return (
    <div className="container-site py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Clasificación automática</p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">TOP 10 en vivo</h1>
          <p className="mt-3 max-w-2xl text-muted">Las noticias más importantes del momento, no las últimas publicadas. La clasificación se recalcula sola cada vez que entran noticias nuevas.</p>
        </div>
        <LiveStatus />
      </div>
      <div className="mt-8 grid gap-10 lg:grid-cols-[minmax(0,1fr)_380px]">
        {top.length ? <Top10 stories={top} showHeader={false} /> : <p className="text-muted">Aún no hay suficientes noticias para el ranking.</p>}
        <aside className="card h-fit p-6">
          <h2 className="text-[15px] font-bold">Cómo se calcula</h2>
          <ul className="mt-4 space-y-4">
            {FACTORS.map(([n, w, d]) => (
              <li key={n}>
                <p className="flex justify-between text-[14px] font-semibold"><span>{n}</span><span className="font-mono text-accent">{w}</span></p>
                <p className="mt-1 text-[13px] leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ul>
          <div className="mt-5 space-y-2 border-t border-line pt-4 text-[13px] leading-relaxed text-muted">
            <p><strong className="text-ink">Actualidad:</strong> la puntuación se multiplica por un factor que decae con la edad del acontecimiento (desde su primera publicación). Una noticia antigua no puede volver a subir por muchas visitas que reciba.</p>
            <p><strong className="text-ink">TOP 1</strong> exige menos de 24 h y estar confirmada por 3+ medios o tener importancia máxima. <strong className="text-ink">TOP 2</strong>, menos de 48 h. Las afirmaciones sin verificar no pueden ser TOP 1.</p>
          </div>
        </aside>
      </div>
    </div>
  );
}
