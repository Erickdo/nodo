import type { Metadata } from "next";
import Link from "next/link";
import { MomentumBadge, Sparkline } from "@/components/Sections";
import { SetupState } from "@/components/SetupState";
import { api, safe } from "@/lib/api";
import { categoryName } from "@/lib/site";
import type { RadarTopic } from "@/lib/types";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: "Radar tecnológico mundial: tendencias de hoy",
  description: "Qué empresas, tecnologías y personas dominan las noticias tecnológicas internacionales en las últimas 24 horas.",
  alternates: { canonical: "/radar" },
};

function Column({ title, topics }: { title: string; topics: RadarTopic[] }) {
  return (
    <section className="card p-5">
      <h2 className="eyebrow mb-4">{title}</h2>
      {topics.length ? (
        <ol className="space-y-4">
          {topics.map((t, i) => (
            <li key={t.name}>
              <Link href={`/buscar?entidad=${encodeURIComponent(t.name)}`} className="group block">
                <div className="flex items-center gap-3">
                  <span className="w-5 font-mono text-[12px] text-faint">{i + 1}</span>
                  <span className="flex-1 truncate font-semibold group-hover:text-accent">{t.name}</span>
                  <MomentumBadge topic={t} />
                </div>
                <div className="ml-8 mt-1.5 flex items-center gap-3">
                  <div className="h-1.5 flex-1 rounded bg-raised"><div className="h-full rounded bg-gradient-to-r from-accent to-signal" style={{ width: `${Math.max(4, t.intensity * 100)}%` }} /></div>
                  <Sparkline values={t.hourly} className="h-5 w-16" />
                </div>
                <p className="ml-8 mt-1 text-[11.5px] text-muted">{t.stories_24h} noticias · {t.coverage_24h} medios · media diaria {t.baseline_daily}</p>
              </Link>
            </li>
          ))}
        </ol>
      ) : <p className="text-[13px] text-muted">Sin datos suficientes todavía.</p>}
    </section>
  );
}

export default async function RadarPage() {
  const radar = await safe(api.radar());
  if (!radar) return <SetupState status={null} apiDown />;
  const cats = radar.categories_24h ?? [];
  const maxCat = Math.max(...cats.map((c) => c.stories), 1);
  return (
    <div className="container-site py-10">
      <p className="eyebrow">Inteligencia informativa · últimas {radar.window_hours ?? 24} h</p>
      <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">Radar tecnológico mundial</h1>
      <p className="mt-3 max-w-3xl text-muted">
        Calculado a partir de {radar.total_stories_24h} acontecimientos deduplicados de las últimas 24 horas. El impulso compara la cobertura de hoy con la media diaria de los 6 días anteriores.
      </p>
      <div className="mt-8 grid gap-6 lg:grid-cols-3">
        <Column title="Empresas y organizaciones" topics={radar.companies ?? []} />
        <Column title="Tecnologías y productos" topics={radar.technologies ?? []} />
        <Column title="Personas" topics={radar.people ?? []} />
      </div>
      {cats.length > 0 && (
        <section className="card mt-6 p-5">
          <h2 className="eyebrow mb-4">Actividad por categoría (24 h)</h2>
          <ul className="grid gap-x-10 gap-y-3 md:grid-cols-2">
            {cats.map((c) => (
              <li key={c.slug}>
                <Link href={`/categoria/${c.slug}`} className="group grid grid-cols-[150px_1fr_32px] items-center gap-3 text-[13px]">
                  <span className="truncate group-hover:text-accent">{categoryName(c.slug)}</span>
                  <span className="h-2 rounded bg-raised"><span className="block h-full rounded bg-accent" style={{ width: `${(c.stories / maxCat) * 100}%` }} /></span>
                  <span className="text-right font-mono text-muted">{c.stories}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
