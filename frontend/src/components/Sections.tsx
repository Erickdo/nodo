import Link from "next/link";
import { ArrowRight, ArrowUpRight, Pulse, TrendDown, TrendUp } from "@phosphor-icons/react/dist/ssr";
import type { CategoryBlock, RadarTopic, Story } from "@/lib/types";
import { CategoryIcon } from "./Icons";
import { StoryMeta, TierBadge, TimeAgo } from "./Meta";
import { StoryCard } from "./StoryCard";
import { StoryImage } from "./StoryImage";

export function Hero({ story }: { story: Story }) {
  return (
    <article className="group relative overflow-hidden card lg:sticky lg:top-24 lg:min-h-[560px]">
      <StoryImage src={story.image_url} alt={story.title} category={story.category.slug} categoryName={story.category.name}
        className="aspect-[4/5] sm:aspect-[16/9] lg:absolute lg:inset-0 lg:aspect-auto" priority />
      <div className="absolute inset-0 bg-gradient-to-t from-black via-black/70 to-transparent" />
      <div className="absolute inset-x-0 bottom-0 p-5 sm:p-8">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <TierBadge tier={story.tier} />
          <Link href={`/categoria/${story.category.slug}`} className="relative z-10 rounded-md bg-white/10 px-2 py-0.5 text-[12px] font-medium text-white backdrop-blur hover:bg-white/20">
            {story.category.name}
          </Link>
          {story.is_breaking && <span className="rounded-md bg-alert px-2 py-0.5 font-mono text-[10px] font-bold tracking-wider text-white">ÚLTIMA HORA</span>}
        </div>
        <h1 className="max-w-3xl text-balance text-[26px] font-bold leading-[1.12] tracking-tight text-white sm:text-[38px]">
          <Link href={`/noticia/${story.slug}`} className="link-cover">{story.title}</Link>
        </h1>
        {story.summary && <p className="mt-3 line-clamp-3 max-w-2xl text-[15px] leading-relaxed text-white/80 sm:text-[16px]">{story.summary}</p>}
        <div className="relative z-10 mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px] text-white/70">
          {story.source && <span className="font-semibold text-white">{story.source.name}</span>}
          <TimeAgo iso={story.published_at} className="font-mono text-[12px]" />
          {story.source_count > 1 && <span>Confirmada por {story.source_count} medios</span>}
          <Link href={`/noticia/${story.slug}`} className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-[13px] font-semibold text-black transition hover:bg-accent hover:text-white">
            Leer noticia completa <ArrowRight size={14} weight="bold" />
          </Link>
        </div>
      </div>
    </article>
  );
}

export function Top10({ stories, showHeader = true }: { stories: Story[]; showHeader?: boolean }) {
  const max = Math.max(...stories.map((s) => s.score), 1);
  return (
    <section aria-labelledby="top10-title" className="card flex flex-col p-5">
      {showHeader && (
        <div className="mb-2 flex items-center justify-between">
          <h2 id="top10-title" className="flex items-center gap-2 text-[13px] font-bold uppercase tracking-[0.16em]">
            <Pulse size={18} weight="bold" className="text-signal" aria-hidden /> TOP 10 en vivo
          </h2>
          <Link href="/top" className="text-[12px] text-muted hover:text-accent">Cómo se calcula</Link>
        </div>
      )}
      <ol className="divide-y divide-line">
        {stories.map((s, i) => (
          <li key={s.id} className="group relative flex gap-3 py-2.5">
            <span className="w-7 shrink-0 font-mono text-[22px] font-bold leading-none text-faint group-hover:text-accent">{String(i + 1).padStart(2, "0")}</span>
            <div className="min-w-0 flex-1">
              <h3 className="line-clamp-2 text-[14.5px] font-semibold leading-snug group-hover:text-accent">
                <Link href={`/noticia/${s.slug}`} className="link-cover">{s.title}</Link>
              </h3>
              <div className="mt-1.5 flex items-center gap-2 text-[11.5px] text-muted">
                <TierBadge tier={s.tier} />
                <span className="truncate">{s.source?.name}</span>
                <TimeAgo iso={s.published_at} className="shrink-0 font-mono" />
              </div>
              <div className="mt-2 h-[3px] overflow-hidden rounded bg-raised" aria-label={`Relevancia ${Math.round(s.score)} de 100`}>
                <div className="h-full rounded bg-gradient-to-r from-accent to-signal" style={{ width: `${(s.score / max) * 100}%` }} />
              </div>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function Sparkline({ values, className = "h-6 w-20" }: { values: number[]; className?: string }) {
  const max = Math.max(...values, 1);
  const w = 100, h = 24;
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * w},${h - (v / max) * (h - 2) - 1}`).join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" className={className} aria-hidden>
      <polyline points={`0,${h} ${pts} ${w},${h}`} className="fill-accent/15" stroke="none" />
      <polyline points={pts} fill="none" className="stroke-accent" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function MomentumBadge({ topic }: { topic: RadarTopic }) {
  if (topic.status === "nuevo")
    return <span className="rounded bg-signal/15 px-1.5 font-mono text-[10px] font-semibold uppercase text-signal">nuevo</span>;
  if (topic.status === "en alza")
    return <span className="inline-flex items-center gap-1 font-mono text-[11px] text-signal"><TrendUp size={13} weight="bold" />+{Math.round(topic.momentum * 100)}%</span>;
  if (topic.status === "a la baja")
    return <span className="inline-flex items-center gap-1 font-mono text-[11px] text-faint"><TrendDown size={13} weight="bold" />{Math.round(topic.momentum * 100)}%</span>;
  return <span className="font-mono text-[11px] text-muted">estable</span>;
}

export function RadarStrip({ topics }: { topics: RadarTopic[] }) {
  if (!topics.length) return null;
  return (
    <section aria-labelledby="radar-title">
      <div className="mb-4 flex items-end justify-between gap-4">
        <div>
          <h2 id="radar-title" className="section-title">Radar tecnológico mundial</h2>
          <p className="mt-1 text-[13px] text-muted">Lo que domina la cobertura internacional en las últimas 24 horas, calculado a partir de las noticias recopiladas.</p>
        </div>
        <Link href="/radar" className="hidden shrink-0 items-center gap-1 text-[13px] font-medium text-accent hover:underline sm:inline-flex">
          Ver radar completo <ArrowUpRight size={14} />
        </Link>
      </div>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {topics.slice(0, 12).map((t, i) => (
          <li key={t.name}>
            <Link href={`/buscar?entidad=${encodeURIComponent(t.name)}`}
              className="group flex h-full flex-col rounded-xl border border-line bg-surface p-3 transition-colors hover:border-accent/60">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] text-faint">#{i + 1}</span>
                <MomentumBadge topic={t} />
              </div>
              <span className="mt-1.5 truncate text-[15px] font-semibold group-hover:text-accent">{t.name}</span>
              <span className="text-[11.5px] text-muted">{t.stories_24h} {t.stories_24h === 1 ? "noticia" : "noticias"} · {t.coverage_24h} medios</span>
              <Sparkline values={t.hourly} className="mt-2 h-6 w-full" />
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function CategoryBlocks({ blocks }: { blocks: CategoryBlock[] }) {
  const withStories = blocks.filter((b) => b.stories.length);
  if (!withStories.length) return null;
  return (
    <section aria-labelledby="cats-title">
      <h2 id="cats-title" className="section-title mb-6">Tecnología por categoría</h2>
      <div className="grid gap-x-8 gap-y-10 md:grid-cols-2 xl:grid-cols-3">
        {withStories.map((b) => (
          <div key={b.slug}>
            <Link href={`/categoria/${b.slug}`} className="group mb-3 flex items-center gap-2 border-b border-ink/80 pb-2">
              <CategoryIcon slug={b.slug} size={18} className="text-accent" />
              <h3 className="text-[15px] font-bold tracking-tight group-hover:text-accent">{b.name}</h3>
              <ArrowRight size={14} className="ml-auto text-faint group-hover:text-accent" />
            </Link>
            <StoryCard story={b.stories[0]} variant="feature" className="mb-1" />
            <div className="divide-y divide-line">
              {b.stories.slice(1).map((s) => <StoryCard key={s.id} story={s} variant="mini" />)}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

export function TopStoriesGrid({ stories }: { stories: Story[] }) {
  if (!stories.length) return null;
  return (
    <section aria-labelledby="top-stories-title">
      <h2 id="top-stories-title" className="section-title mb-5">Top Stories</h2>
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {stories.map((s, i) => <StoryCard key={s.id} story={s} className={i < 3 ? "animate-rise" : ""} />)}
      </div>
    </section>
  );
}

export { StoryMeta };
