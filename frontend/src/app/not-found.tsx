import Link from "next/link";
import { NodoMark } from "@/components/Brand";

export default function NotFound() {
  return (
    <div className="container-site flex flex-col items-center py-24 text-center">
      <NodoMark className="h-12 w-12" />
      <p className="eyebrow mt-6">Error 404</p>
      <h1 className="mt-2 text-3xl font-bold">No encontramos esta página</h1>
      <p className="mt-3 max-w-md text-muted">Puede que la noticia haya sido retirada o que el enlace sea incorrecto.</p>
      <div className="mt-6 flex gap-3">
        <Link href="/" className="rounded-full bg-accent px-5 py-2.5 font-semibold text-white">Ir a la portada</Link>
        <Link href="/buscar" className="rounded-full border border-line px-5 py-2.5 font-semibold">Buscar</Link>
      </div>
    </div>
  );
}
