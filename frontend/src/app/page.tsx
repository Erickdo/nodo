import Link from "next/link";
import { BreakingTicker } from "@/components/Chrome";
import { LatestFeed } from "@/components/LatestFeed";
import { CategoryBlocks, Hero, RadarStrip, Top10, TopStoriesGrid } from "@/components/Sections";
import { SetupState } from "@/components/SetupState";
import { CategoryIcon } from "@/components/Icons";
import { api, safe } from "@/lib/api";
import { intervalLabel } from "@/lib/format";
import { CATEGORIES } from "@/lib/site";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  const home = await safe(api.home());
  if (!home) return <SetupState status={null} apiDown />;
  if (!home.status.configured || !home.hero) return <SetupState status={home.status} sources={home.sources} />;

  const top10 = home.top10 ?? [];
  const heroId = home.hero.id;
  const topStories = top10.filter((s) => s.id !== heroId).slice(0, 6);

  return (
    <>
      <BreakingTicker stories={home.breaking ?? []} />
      <div className="container-site space-y-14 pt-6 sm:pt-8">
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px] lg:items-start">
          <Hero story={home.hero} />
          <Top10 stories={top10} />
        </div>

        <TopStoriesGrid stories={topStories} />

        {home.radar && <RadarStrip topics={home.radar.topics} />}

        <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_320px]">
          <section aria-labelledby="latest-title">
            <div className="mb-2 flex items-baseline justify-between">
              <h2 id="latest-title" className="section-title flex-1">Últimas noticias</h2>
            </div>
            <p className="mb-2 text-[13px] text-muted">
              Orden cronológico de todas las categorías · fuentes revisadas automáticamente {intervalLabel(home.status.poll_interval_seconds)}.
            </p>
            <LatestFeed initial={home.latest ?? []} />
          </section>
          <aside className="space-y-6 lg:sticky lg:top-24 lg:self-start">
            <div className="card p-5">
              <p className="eyebrow mb-3">Explorar categorías</p>
              <ul className="grid grid-cols-2 gap-1.5 lg:grid-cols-1">
                {CATEGORIES.map((c) => (
                  <li key={c.slug}>
                    <Link href={`/categoria/${c.slug}`} className="flex items-center gap-2.5 rounded-lg px-2 py-1.5 text-[14px] text-muted transition hover:bg-raised hover:text-ink">
                      <CategoryIcon slug={c.slug} size={17} className="text-accent" /> {c.name}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
            <div className="card p-5 text-[13px] text-muted">
              <p className="eyebrow mb-3">Cobertura</p>
              <dl className="grid grid-cols-2 gap-3 font-mono">
                <div><dt className="text-[11px] text-faint">Noticias 24 h</dt><dd className="text-2xl text-ink">{home.status.stories_24h}</dd></div>
                <div><dt className="text-[11px] text-faint">Fuentes activas</dt><dd className="text-2xl text-ink">{home.status.sources_healthy}</dd></div>
              </dl>
              <Link href="/fuentes" className="mt-4 inline-block text-accent hover:underline">Fuentes y metodología →</Link>
            </div>
          </aside>
        </div>

        {home.categories && <CategoryBlocks blocks={home.categories} />}
      </div>
    </>
  );
}
