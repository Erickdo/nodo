import type { MetadataRoute } from "next";
import { api, safe } from "@/lib/api";
import { CATEGORIES, SITE } from "@/lib/site";

export const revalidate = 600;

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const now = new Date();
  const fixed = ["", "/top", "/radar", "/ultimas", "/fuentes"].map((p) => ({
    url: `${SITE.url}${p}`, lastModified: now, changeFrequency: "hourly" as const, priority: p === "" ? 1 : 0.8,
  }));
  const cats = CATEGORIES.map((c) => ({ url: `${SITE.url}/categoria/${c.slug}`, lastModified: now, changeFrequency: "hourly" as const, priority: 0.7 }));
  const stories = (await safe(api.sitemap())) ?? [];
  return [
    ...fixed, ...cats,
    ...stories.map((s) => ({ url: `${SITE.url}/noticia/${s.slug}`, lastModified: new Date(s.updated_at), changeFrequency: "daily" as const, priority: 0.6 })),
  ];
}
