const TZ = process.env.NEXT_PUBLIC_DISPLAY_TZ || undefined; // por defecto, la zona del navegador

export function formatDateTime(iso: string | null | undefined, opts?: { withYear?: boolean }) {
  if (!iso) return "";
  const d = new Date(iso);
  return new Intl.DateTimeFormat("es", {
    day: "numeric",
    month: "short",
    ...(opts?.withYear ? { year: "numeric" } : {}),
    hour: "2-digit",
    minute: "2-digit",
    timeZone: TZ,
  }).format(d);
}

export function relativeTime(iso: string | null | undefined, now = Date.now()) {
  if (!iso) return "";
  const diff = Math.round((now - new Date(iso).getTime()) / 1000);
  if (diff < 45) return "hace unos segundos";
  const m = Math.round(diff / 60);
  if (m < 60) return `hace ${m} min`;
  const h = Math.round(m / 60);
  if (h < 24) return `hace ${h} h`;
  const d = Math.round(h / 24);
  return d === 1 ? "ayer" : `hace ${d} días`;
}

export function intervalLabel(seconds: number) {
  const m = Math.round(seconds / 60);
  return m >= 60 ? `cada ${Math.round(m / 60)} h` : `cada ${m} min`;
}

export const LANG_NAMES: Record<string, string> = { en: "inglés", es: "español", fr: "francés", de: "alemán", pt: "portugués" };
