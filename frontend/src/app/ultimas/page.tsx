import type { Metadata } from "next";
import { LatestFeed } from "@/components/LatestFeed";
import { SetupState } from "@/components/SetupState";
import { api, safe } from "@/lib/api";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: "Últimas noticias de tecnología",
  description: "Feed cronológico con las noticias tecnológicas más recientes de todas las categorías.",
  alternates: { canonical: "/ultimas" },
};

export default async function LatestPage() {
  const stories = await safe(api.stories({ limit: 30 }));
  if (!stories) return <SetupState status={null} apiDown />;
  return (
    <div className="container-site max-w-4xl py-10">
      <p className="eyebrow">Feed cronológico</p>
      <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">Últimas noticias</h1>
      <p className="mt-3 text-muted">Todas las categorías, de la más reciente a la más antigua. Se actualiza sin recargar la página.</p>
      <div className="mt-6"><LatestFeed initial={stories} pageSize={30} /></div>
    </div>
  );
}
