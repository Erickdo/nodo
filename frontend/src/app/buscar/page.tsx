import type { Metadata } from "next";
import Link from "next/link";
import { MagnifyingGlass } from "@phosphor-icons/react/dist/ssr";
import { StoryCard } from "@/components/StoryCard";
import { ApiError, api } from "@/lib/api";
import { CATEGORIES } from "@/lib/site";
import type { SearchResult } from "@/lib/types";
import { cleanDate, cleanInput } from "@/lib/security";

export const dynamic = "force-dynamic";
type SP = Promise<Record<string, string | undefined>>;

export async function generateMetadata({ searchParams }: { searchParams: SP }): Promise<Metadata> {
  const sp = await searchParams;
  const term = cleanInput(sp.q || sp.entidad, 80);
  return { title: term ? `Noticias sobre ${term}` : "Buscador", robots: { index: false, follow: true } };
}

const input = "h-10 rounded-lg border border-line bg-surface px-3 text-[14px] outline-none focus:border-accent";

export default async function SearchPage({ searchParams }: { searchParams: SP }) {
  const sp = await searchParams;
  // Todo lo que llega por la URL se limpia y valida antes de usarlo (el backend lo vuelve a validar).
  const desde = cleanDate(sp.desde), hasta = cleanDate(sp.hasta);
  const categoria = CATEGORIES.some((c) => c.slug === sp.categoria) ? sp.categoria : undefined;
  const pagina = /^\d{1,3}$/.test(sp.pagina ?? "") ? sp.pagina : undefined;
  const params = {
    q: cleanInput(sp.q, 200) || undefined, entity: cleanInput(sp.entidad, 80) || undefined, category: categoria,
    source: /^[a-z0-9.-]{1,160}$/i.test(sp.fuente ?? "") ? sp.fuente : undefined,
    from: desde ? `${desde}T00:00:00Z` : undefined, to: hasta ? `${hasta}T23:59:59Z` : undefined,
    sort: sp.orden === "fecha" ? "date" : "relevance", page: pagina,
  };
  const hasQuery = Boolean(params.q || params.entity || params.category || params.source || params.from || params.to);
  let result: SearchResult | null = null;
  let error = false;
  if (hasQuery) {
    try { result = await api.search(params); } catch (e) { error = !(e instanceof ApiError && e.status === 422); }
  }
  const page = result?.page ?? 1;
  const pages = result ? Math.ceil(result.total / result.page_size) : 0;
  const pageLink = (p: number) => `/buscar?${new URLSearchParams({ ...Object.fromEntries(Object.entries(sp).filter(([, v]) => v) as [string, string][]), pagina: String(p) })}`;

  return (
    <div className="container-site max-w-5xl py-10">
      <h1 className="text-3xl font-bold tracking-tight">Buscador</h1>
      <p className="mt-2 text-muted">Busca por empresa, persona, tecnología, palabra clave, categoría, fuente o fecha.</p>
      <form method="get" action="/buscar" role="search" className="mt-6 grid gap-3">
        <div className="flex gap-2">
          <label className="relative flex-1">
            <span className="sr-only">Palabras clave</span>
            <MagnifyingGlass size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" aria-hidden />
            <input name="q" defaultValue={params.q} maxLength={200} placeholder='Ej.: OpenAI, "zero-day", chips NVIDIA' className={`${input} h-12 w-full pl-10 text-[16px]`} />
          </label>
          <button className="h-12 rounded-lg bg-accent px-6 font-semibold text-white">Buscar</button>
        </div>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-6">
          <input name="entidad" defaultValue={params.entity} maxLength={80} placeholder="Empresa o persona" aria-label="Entidad" className={`${input} col-span-2`} />
          <select name="categoria" defaultValue={categoria ?? ""} aria-label="Categoría" className={input}>
            <option value="">Todas las categorías</option>
            {CATEGORIES.map((c) => <option key={c.slug} value={c.slug}>{c.name}</option>)}
          </select>
          <input name="fuente" defaultValue={params.source} maxLength={160} pattern="[A-Za-z0-9.\-]+" placeholder="Fuente (p. ej. theverge.com)" aria-label="Fuente" className={input} />
          <input type="date" name="desde" defaultValue={desde} aria-label="Desde" className={input} />
          <input type="date" name="hasta" defaultValue={hasta} aria-label="Hasta" className={input} />
        </div>
        <div className="flex items-center gap-4 text-[13px] text-muted">
          <label className="flex items-center gap-1.5"><input type="radio" name="orden" value="relevancia" defaultChecked={sp.orden !== "fecha"} /> Relevancia y actualidad</label>
          <label className="flex items-center gap-1.5"><input type="radio" name="orden" value="fecha" defaultChecked={sp.orden === "fecha"} /> Más recientes</label>
        </div>
      </form>

      <div className="mt-10">
        {error && <p className="text-alert">No se pudo completar la búsqueda. Inténtalo de nuevo.</p>}
        {result && (
          <>
            <p className="eyebrow mb-2">{result.total} {result.total === 1 ? "resultado" : "resultados"}</p>
            {result.total === 0 ? (
              <p className="py-10 text-muted">No encontramos noticias con esos criterios en el archivo recopilado.</p>
            ) : (
              <div className="divide-y divide-line">{result.results.map((s) => <StoryCard key={s.id} story={s} variant="row" />)}</div>
            )}
            {pages > 1 && (
              <nav className="mt-6 flex items-center justify-between text-[14px]" aria-label="Paginación">
                {page > 1 ? <Link href={pageLink(page - 1)} className="text-accent">← Anterior</Link> : <span />}
                <span className="font-mono text-muted">{page} / {pages}</span>
                {page < pages ? <Link href={pageLink(page + 1)} className="text-accent">Siguiente →</Link> : <span />}
              </nav>
            )}
          </>
        )}
      </div>
    </div>
  );
}
