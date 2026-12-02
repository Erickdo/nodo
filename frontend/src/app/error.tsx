"use client";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="container-site py-24 text-center">
      <p className="eyebrow">Error</p>
      <h1 className="mt-2 text-3xl font-bold">Algo salió mal al cargar esta página</h1>
      <p className="mt-3 text-muted">El problema ha quedado registrado. Puedes intentarlo de nuevo.</p>
      <button onClick={reset} className="mt-6 rounded-full bg-accent px-5 py-2.5 font-semibold text-white">Reintentar</button>
    </div>
  );
}
