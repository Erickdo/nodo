import Link from "next/link";
import { CATEGORIES, SITE } from "@/lib/site";
import type { Story } from "@/lib/types";
import { Logo } from "./Brand";
import { DesktopNav, HeaderSearch, MobileNav, ThemeToggle } from "./HeaderClient";
import { LiveStatus } from "./Live";
import { safeUrl } from "@/lib/security";

export function Header() {
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-bg/80 backdrop-blur-xl">
      <div className="container-site flex h-16 items-center justify-between gap-4">
        <div className="flex items-center gap-8">
          <Logo />
          <DesktopNav />
        </div>
        <div className="flex items-center gap-1.5">
          <span className="mr-1 hidden md:inline-flex xl:hidden 2xl:inline-flex"><LiveStatus /></span>
          <HeaderSearch />
          <ThemeToggle />
          <MobileNav />
        </div>
      </div>
    </header>
  );
}

/** Barra de última hora con desplazamiento horizontal (se pausa al pasar el cursor). */
export function BreakingTicker({ stories }: { stories: Story[] }) {
  if (!stories.length) return null;
  const items = [...stories, ...stories];
  return (
    <div className="border-b border-line bg-surface">
      <div className="container-site flex h-10 items-center gap-4 overflow-hidden">
        <span className="flex shrink-0 items-center gap-2 rounded bg-alert px-2 py-0.5 font-mono text-[10.5px] font-bold tracking-wider text-white">
          <span className="h-1.5 w-1.5 animate-pulseDot rounded-full bg-white" /> ÚLTIMA HORA
        </span>
        <div className="relative flex-1 overflow-hidden [mask-image:linear-gradient(90deg,transparent,black_4%,black_96%,transparent)]">
          <ul className="flex w-max animate-ticker gap-10 hover:[animation-play-state:paused]">
            {items.map((s, i) => (
              <li key={`${s.id}-${i}`} className="flex items-center gap-2 whitespace-nowrap text-[13.5px]" aria-hidden={i >= stories.length}>
                <span className="font-mono text-[10.5px] text-accent">{s.category.name.toUpperCase()}</span>
                <Link href={`/noticia/${s.slug}`} tabIndex={i >= stories.length ? -1 : 0} className="font-medium hover:text-accent">{s.title}</Link>
                {s.source && <span className="text-faint">· {s.source.name}</span>}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

export function Footer({ version }: { version?: string }) {
  const year = new Date().getFullYear();
  return (
    <footer className="mt-20 border-t border-line">
      <div className="container-site grid gap-10 py-12 md:grid-cols-[1.3fr_2fr]">
        <div>
          <Logo />
          <p className="mt-4 max-w-sm text-[14px] leading-relaxed text-muted">{SITE.description}</p>
          <p className="mt-3 font-mono text-[11px] uppercase tracking-[0.16em] text-faint">{SITE.tagline}</p>
        </div>
        <div className="grid grid-cols-2 gap-8 sm:grid-cols-3">
          <div>
            <p className="eyebrow mb-3">Secciones</p>
            <ul className="space-y-2 text-[14px]">
              <li><Link href="/top" className="text-muted hover:text-ink">TOP 10 en vivo</Link></li>
              <li><Link href="/radar" className="text-muted hover:text-ink">Radar tecnológico</Link></li>
              <li><Link href="/ultimas" className="text-muted hover:text-ink">Últimas noticias</Link></li>
              <li><Link href="/buscar" className="text-muted hover:text-ink">Buscador</Link></li>
            </ul>
          </div>
          <div className="col-span-1 sm:col-span-2">
            <p className="eyebrow mb-3">Categorías</p>
            <ul className="grid grid-cols-1 gap-2 text-[14px] sm:grid-cols-2">
              {CATEGORIES.map((c) => (
                <li key={c.slug}><Link href={`/categoria/${c.slug}`} className="text-muted hover:text-ink">{c.name}</Link></li>
              ))}
            </ul>
          </div>
        </div>
      </div>
      <div className="border-t border-line">
        <div className="container-site flex flex-col gap-2 py-5 text-[12px] text-faint sm:flex-row sm:items-center sm:justify-between">
          <p>
            © {year} {SITE.name}. Resúmenes generados automáticamente a partir de fuentes públicas; cada noticia enlaza a su medio original.{" "}
            <Link href="/fuentes" className="underline-offset-2 hover:text-ink hover:underline">Fuentes y metodología</Link>
          </p>
          <p className="font-mono">
            {safeUrl(SITE.developer.url) ? (
              <a href={safeUrl(SITE.developer.url)} target="_blank" rel="noopener" className="hover:text-ink">Developed by {SITE.developer.name}</a>
            ) : (
              <>Developed by {SITE.developer.name}</>
            )}{" "}· v{version ?? SITE.version}
          </p>
        </div>
      </div>
    </footer>
  );
}
