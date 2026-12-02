import type {
  HomeData, PlatformStatus, Radar, SearchResult, SourceStatus, Story, StoryDetail,
} from "./types";

/** En el servidor usamos la red interna de Docker; en el navegador, la misma URL pública (proxy /api). */
const SERVER_BASE = process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const CLIENT_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function get<T>(path: string, init?: RequestInit & { revalidate?: number }): Promise<T> {
  const base = typeof window === "undefined" ? SERVER_BASE : CLIENT_BASE;
  const { revalidate, ...rest } = init ?? {};
  const res = await fetch(`${base}${path}`, {
    ...rest,
    headers: { Accept: "application/json", ...(rest.headers ?? {}) },
    ...(typeof window === "undefined"
      ? revalidate !== undefined
        ? { next: { revalidate } }
        : { cache: "no-store" as const }
      : {}),
  });
  if (!res.ok) throw new ApiError(res.status, `${res.status} ${path}`);
  return res.json() as Promise<T>;
}

/** Devuelve null si la API no responde, para mostrar un estado de configuración en lugar de romper la página. */
export async function safe<T>(p: Promise<T>): Promise<T | null> {
  try {
    return await p;
  } catch {
    return null;
  }
}

export const api = {
  home: () => get<HomeData>("/api/v1/home"),
  top: () => get<Story[]>("/api/v1/top"),
  stories: (params: { category?: string; before?: string; limit?: number } = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v !== undefined && q.set(k, String(v)));
    return get<Story[]>(`/api/v1/stories?${q}`);
  },
  story: (slug: string) => get<StoryDetail>(`/api/v1/stories/${encodeURIComponent(slug)}`),
  category: (slug: string) =>
    get<{ slug: string; name: string; description: string; stories: Story[] }>(
      `/api/v1/categories/${encodeURIComponent(slug)}?limit=40`,
    ),
  search: (params: Record<string, string | undefined>) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v && q.set(k, v));
    return get<SearchResult>(`/api/v1/search?${q}`);
  },
  radar: () => get<Radar>("/api/v1/radar"),
  status: () => get<PlatformStatus>("/api/v1/status"),
  sources: () => get<SourceStatus[]>("/api/v1/sources"),
  sitemap: () => get<{ slug: string; updated_at: string }[]>("/api/v1/sitemap", { revalidate: 600 }),
};
