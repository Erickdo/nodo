import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { CategoryIcon } from "@/components/Icons";
import { LatestFeed } from "@/components/LatestFeed";
import { StoryCard } from "@/components/StoryCard";
import { SetupState } from "@/components/SetupState";
import { ApiError, api } from "@/lib/api";
import { CATEGORIES } from "@/lib/site";

export const dynamic = "force-dynamic";
type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const cat = CATEGORIES.find((c) => c.slug === slug);
  if (!cat) return {};
  return {
    title: `${cat.name}: últimas noticias`,
    description: `Noticias de ${cat.name.toLowerCase()} recopiladas de fuentes internacionales y resumidas en español.`,
    alternates: { canonical: `/categoria/${slug}` },
  };
}

export default async function CategoryPage({ params }: Props) {
  const { slug } = await params;
  if (!CATEGORIES.some((c) => c.slug === slug)) notFound();
  let data;
  try {
    data = await api.category(slug);
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) notFound();
    return <SetupState status={null} apiDown />;
  }
  const [first, ...rest] = data.stories;
  return (
    <div className="container-site py-10">
      <div className="flex items-center gap-3">
        <span className="grid h-11 w-11 place-items-center rounded-xl border border-line bg-surface"><CategoryIcon slug={slug} size={22} className="text-accent" /></span>
        <div>
          <p className="eyebrow">Categoría</p>
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{data.name}</h1>
        </div>
      </div>
      <p className="mt-3 max-w-2xl text-muted">{data.description}</p>
      {first ? (
        <div className="mt-8 grid gap-10 lg:grid-cols-[minmax(0,1fr)_340px]">
          <div>
            <StoryCard story={first} />
            <div className="mt-4"><LatestFeed initial={rest} category={slug} pageSize={39} /></div>
          </div>
          <aside className="hidden lg:block">
            <p className="eyebrow mb-3">Lo más relevante</p>
            <div className="divide-y divide-line">
              {[...data.stories].sort((a, b) => b.score - a.score).slice(0, 6).map((s) => <StoryCard key={s.id} story={s} variant="mini" />)}
            </div>
          </aside>
        </div>
      ) : (
        <p className="mt-10 text-muted">Todavía no hay noticias en esta categoría.</p>
      )}
    </div>
  );
}
