"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { List, MagnifyingGlass, Moon, Sun, X } from "@phosphor-icons/react/dist/ssr";
import { CATEGORIES, NAV } from "@/lib/site";
import { cleanInput } from "@/lib/security";

export function ThemeToggle() {
  const [dark, setDark] = useState(true);
  useEffect(() => setDark(document.documentElement.classList.contains("dark")), []);
  const toggle = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    try { localStorage.setItem("theme", next ? "dark" : "light"); } catch { /* modo privado */ }
  };
  return (
    <button onClick={toggle} aria-label={dark ? "Cambiar a tema claro" : "Cambiar a tema oscuro"}
      className="grid h-9 w-9 place-items-center rounded-lg text-muted transition-colors hover:bg-raised hover:text-ink">
      {dark ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  );
}

export function HeaderSearch() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => { if (open) input.current?.focus(); }, [open]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "/" && !(e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement)) {
        e.preventDefault(); setOpen(true);
      }
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  return (
    <div className="relative">
      {open ? (
        <form role="search" onSubmit={(e) => { e.preventDefault(); const term = cleanInput(q, 200); if (term) { router.push(`/buscar?q=${encodeURIComponent(term)}`); setOpen(false); } }}
          className="flex items-center gap-2 rounded-lg border border-line bg-surface px-2.5">
          <MagnifyingGlass size={16} className="text-muted" aria-hidden />
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} onBlur={() => !q && setOpen(false)}
            placeholder="Empresa, tecnología, persona…" aria-label="Buscar noticias" maxLength={200}
            className="h-9 w-44 bg-transparent text-[14px] outline-none placeholder:text-faint sm:w-64" />
        </form>
      ) : (
        <button onClick={() => setOpen(true)} aria-label="Buscar (atajo: /)"
          className="flex h-9 items-center gap-2 rounded-lg px-2.5 text-muted transition-colors hover:bg-raised hover:text-ink">
          <MagnifyingGlass size={18} />
          <kbd className="hidden rounded border border-line px-1.5 font-mono text-[10px] lg:inline">/</kbd>
        </button>
      )}
    </div>
  );
}

export function DesktopNav() {
  const path = usePathname();
  return (
    <nav aria-label="Principal" className="hidden items-center gap-1 xl:flex">
      {NAV.map((n) => {
        const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
        return (
          <Link key={n.href} href={n.href}
            className={`whitespace-nowrap rounded-md px-2.5 py-1.5 text-[13.5px] font-medium transition-colors ${active ? "text-ink" : "text-muted hover:text-ink"}`}
            aria-current={active ? "page" : undefined}>
            {n.label}
            {active && <span className="mx-auto mt-0.5 block h-0.5 w-4 rounded bg-accent" />}
          </Link>
        );
      })}
    </nav>
  );
}

export function MobileNav() {
  const [open, setOpen] = useState(false);
  const path = usePathname();
  useEffect(() => setOpen(false), [path]);
  return (
    <>
      <button onClick={() => setOpen(true)} aria-label="Abrir menú" className="grid h-9 w-9 place-items-center rounded-lg text-muted hover:bg-raised xl:hidden">
        <List size={20} />
      </button>
      {open && (
        <div className="fixed inset-0 z-50 bg-bg/95 backdrop-blur xl:hidden" role="dialog" aria-modal="true">
          <div className="container-site flex h-16 items-center justify-end">
            <button onClick={() => setOpen(false)} aria-label="Cerrar menú" className="grid h-9 w-9 place-items-center rounded-lg hover:bg-raised"><X size={20} /></button>
          </div>
          <nav className="container-site grid gap-1 pb-10">
            {NAV.map((n) => (
              <Link key={n.href} href={n.href} className="border-b border-line py-3 text-xl font-semibold">{n.label}</Link>
            ))}
            <p className="eyebrow mt-6 mb-2">Categorías</p>
            <div className="flex flex-wrap gap-2">
              {CATEGORIES.map((c) => (
                <Link key={c.slug} href={`/categoria/${c.slug}`} className="rounded-full border border-line px-3 py-1.5 text-sm text-muted">{c.name}</Link>
              ))}
            </div>
          </nav>
        </div>
      )}
    </>
  );
}
