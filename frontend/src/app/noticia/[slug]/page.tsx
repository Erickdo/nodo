import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { ArrowSquareOut, Info, SealCheck, SealWarning, Sparkle } from "@phosphor-icons/react/dist/ssr";
import { JsonLd } from "@/components/JsonLd";
import { StoryMeta, TierBadge, TimeAgo } from "@/components/Meta";
import { StoryCard } from "@/components/StoryCard";
import { StoryImage } from "@/components/StoryImage";
import { SummarizeNow } from "@/components/Summarize";
import { SetupState } from "@/components/SetupState";
import { ApiError, api, safe } from "@/lib/api";
import { LANG_NAMES, formatDateTime } from "@/lib/format";
import { SITE } from "@/lib/site";
import { safeUrl } from "@/lib/security";

export const dynamic = "force-dynamic";
type Props = { params: Promise<{ slug: string }> };

const getStory = cache(async (slug: string) => {
  try {
    return await api.story(slug);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return "not-found" as const;
    return null;
  }
});

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const s = await getStory(slug);
  if (!s || s === "not-found") return { title: "Noticia no encontrada" };
  const description = s.summary ?? s.source_excerpt ?? s.original_title ?? s.title;
  return {
    title: s.title,
    description,
    alternates: { canonical: `/noticia/${s.slug}` },
    openGraph: {
      type: "article", title: s.title, description, url: `/noticia/${s.slug}`,
      publishedTime: s.published_at, modifiedTime: s.updated_at, section: s.category.name,
      ...(safeUrl(s.image_url) ? { images: [{ url: safeUrl(s.image_url)! }] } : {}),
    },
    twitter: { card: "summary_large_image", title: s.title, description, ...(safeUrl(s.image_url) ? { images: [safeUrl(s.image_url)!] } : {}) },
  };
}

const pct = (v?: number) => `${Math.round((v ?? 0) * 100)}%`;

export default async function StoryPage({ params }: Props) {
  const { slug } = await params;
  const [s, status] = await Promise.all([getStory(slug), safe(api.status())]);
  if (s === "not-found") notFound();
  if (!s) return <SetupState status={null} apiDown />;
  const b = s.score_breakdown;
  const lang = s.original_language ?? "en";

  return (
    <article className="container-site py-8 sm:py-12">
      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        headline: s.title.slice(0, 110),
        description: s.summary ?? undefined,
        datePublished: s.published_at,
        dateModified: s.updated_at,
        inLanguage: "es",
        articleSection: s.category.name,
        image: safeUrl(s.image_url) ? [safeUrl(s.image_url)] : undefined,
        mainEntityOfPage: `${SITE.url}/noticia/${s.slug}`,
        isBasedOn: s.articles.map((a) => safeUrl(a.url)).filter(Boolean),
        publisher: { "@type": "Organization", name: SITE.name, url: SITE.url },
        about: s.entities.slice(0, 6).map((e) => ({ "@type": "Thing", name: e.name })),
      }} />

      <nav aria-label="Ruta" className="mb-6 flex items-center gap-2 text-[13px] text-muted">
        <Link href="/" className="hover:text-ink">Inicio</Link><span>/</span>
        <Link href={`/categoria/${s.category.slug}`} className="hover:text-ink">{s.category.name}</Link>
      </nav>

      <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <TierBadge tier={s.tier} />
            {s.is_breaking && <span className="rounded bg-alert px-2 py-0.5 font-mono text-[10px] font-bold tracking-wider text-white">ÚLTIMA HORA</span>}
          </div>
          <h1 className="mt-3 text-balance text-[30px] font-bold leading-[1.1] tracking-tight sm:text-[42px]">{s.title}</h1>
          <StoryMeta story={s} className="mt-4 text-[13px]" />

          <StoryImage src={s.image_url} alt={s.title} category={s.category.slug} categoryName={s.category.name}
            className="mt-6 aspect-[16/9] rounded-2xl" priority />
          {s.image_url && s.source && <p className="mt-2 text-[12px] text-faint">Imagen: {s.source.name}</p>}

          {s.verification.status === "review" && (
            <div className="mt-6 flex gap-3 rounded-xl border border-alert/40 bg-alert/5 p-4 text-[14px]">
              <SealWarning size={20} weight="fill" className="shrink-0 text-alert" />
              <p><strong>Información pendiente de confirmación.</strong> {s.verification.note ?? "Contiene afirmaciones que aún no han sido verificadas por otras fuentes."}</p>
            </div>
          )}

          <div className="mt-8 space-y-5">
            {s.summary ? (
              <div>
                <p className="mb-2 flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-accent">
                  <Sparkle size={13} weight="fill" /> {s.translated_only ? "Extracto de la fuente" : "Resumen"}
                  {lang !== "es" && <span className="text-faint">· traducido automáticamente del {LANG_NAMES[lang] ?? lang}</span>}
                </p>
                <p className="text-[19px] leading-relaxed text-ink/90">{s.summary}</p>
              </div>
            ) : (
              <>
                <SummarizeNow slug={s.slug} aiEnabled={Boolean(status?.ai_enabled)} />
                {s.source_excerpt && (
                  <div>
                    <p className="eyebrow mb-2">Extracto publicado por {s.source?.name} ({LANG_NAMES[lang] ?? lang})</p>
                    <blockquote className="border-l-2 border-line pl-4 text-[16px] leading-relaxed text-muted" lang={lang}>{s.source_excerpt}</blockquote>
                  </div>
                )}
              </>
            )}
            {s.original_title && s.original_title !== s.title && (
              <p className="text-[14px] text-muted">
                <span className="eyebrow mr-2">Titular original</span>
                <span lang={lang}>{s.original_title}</span>
              </p>
            )}
          </div>

          {s.source && safeUrl(s.source.url) && (
            <a href={safeUrl(s.source.url)} target="_blank" rel="noopener noreferrer"
              className="mt-8 inline-flex items-center gap-2 rounded-full bg-accent px-6 py-3 text-[15px] font-semibold text-white transition hover:brightness-110">
              Leer la noticia completa en {s.source.name} <ArrowSquareOut size={16} weight="bold" />
            </a>
          )}

          <section className="mt-12" aria-labelledby="coverage">
            <h2 id="coverage" className="section-title mb-4">Cobertura · {s.articles.length} {s.articles.length === 1 ? "artículo" : "artículos"} de {s.source_count} {s.source_count === 1 ? "medio" : "medios"}</h2>
            <ul className="divide-y divide-line rounded-xl border border-line">
              {s.articles.map((a) => (
                <li key={a.id} className="flex items-start justify-between gap-4 p-4">
                  <div className="min-w-0">
                    <p className="text-[13px] font-semibold">{a.publisher} <span className="font-normal text-faint">· {a.domain}</span></p>
                    <p className="mt-1 text-[15px] leading-snug" lang={a.original_language}>{a.original_title}</p>
                    <p className="mt-1 font-mono text-[11.5px] text-muted">
                      Publicado {formatDateTime(a.published_at, { withYear: true })}{a.published_at_estimated && " (estimado)"} · recopilado {formatDateTime(a.collected_at)}
                    </p>
                  </div>
                  <a href={safeUrl(a.url) ?? "#"} target="_blank" rel="noopener noreferrer" className="shrink-0 rounded-lg border border-line p-2 text-muted hover:border-accent hover:text-accent" aria-label={`Abrir en ${a.publisher}`}>
                    <ArrowSquareOut size={16} />
                  </a>
                </li>
              ))}
            </ul>
          </section>
        </div>

        <aside className="space-y-6 lg:sticky lg:top-24 lg:self-start">
          <div className="card p-5">
            <p className="eyebrow mb-4 flex items-center gap-1.5"><Info size={14} /> Por qué es relevante</p>
            <dl className="space-y-3 text-[13px]">
              {[
                ["Importancia", b.importance], ["Confirmación entre fuentes", b.corroboration],
                ["Credibilidad de la fuente", b.credibility], ["Tendencia del tema", b.trend], ["Actualidad", b.freshness],
              ].map(([label, v]) => (
                <div key={label as string}>
                  <div className="flex justify-between"><dt className="text-muted">{label as string}</dt><dd className="font-mono">{pct(v as number)}</dd></div>
                  <div className="mt-1 h-1 rounded bg-raised"><div className="h-full rounded bg-accent" style={{ width: pct(v as number) }} /></div>
                </div>
              ))}
            </dl>
            <p className="mt-4 font-mono text-[12px] text-muted">Puntuación {Math.round(s.score)}/100 · <TimeAgo iso={s.published_at} /></p>
          </div>
          {s.entities.length > 0 && (
            <div className="card p-5">
              <p className="eyebrow mb-3">Menciona</p>
              <div className="flex flex-wrap gap-2">
                {s.entities.map((e) => (
                  <Link key={e.name} href={`/buscar?entidad=${encodeURIComponent(e.name)}`} className="rounded-full border border-line px-3 py-1 text-[13px] text-muted hover:border-accent hover:text-ink">{e.name}</Link>
                ))}
              </div>
            </div>
          )}
          <div className="flex gap-2 rounded-xl border border-line p-4 text-[12px] leading-relaxed text-faint">
            <SealCheck size={16} className="shrink-0" />
            <p>
              {s.translated_only
                ? "Titular y extracto traducidos automáticamente al español a partir de lo publicado por el medio."
                : s.ai_processed
                  ? `Titular y resumen redactados automáticamente con IA (${s.ai_model}) a partir del titular y extracto del medio original.`
                  : "Mostramos el titular y el extracto tal como los publicó el medio."}{" "}
              Para la información completa, consulta siempre la fuente original.
            </p>
          </div>
        </aside>
      </div>

      {s.related.length > 0 && (
        <section className="mt-16" aria-labelledby="related">
          <h2 id="related" className="section-title mb-5">Noticias relacionadas</h2>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {s.related.map((r) => <StoryCard key={r.id} story={r} />)}
          </div>
        </section>
      )}
    </article>
  );
}
