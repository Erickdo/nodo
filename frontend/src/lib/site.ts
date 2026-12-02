export const SITE = {
  // Identidad del portal (independiente del desarrollador). Cámbiala con NEXT_PUBLIC_PORTAL_NAME.
  name: process.env.NEXT_PUBLIC_PORTAL_NAME || "NODO",
  tagline: process.env.NEXT_PUBLIC_PORTAL_TAGLINE || "The World of Technology, in Real Time.",
  category: "Technology News & Intelligence",
  description:
    "Las noticias tecnológicas más importantes del mundo, recopiladas, verificadas entre fuentes, clasificadas y resumidas en español de forma automática.",
  url: (process.env.NEXT_PUBLIC_SITE_URL || "http://localhost").replace(/\/$/, ""),
  locale: "es_ES",
  version: "1.0.0",
  developer: { name: "NexTech 360", url: process.env.NEXT_PUBLIC_DEVELOPER_URL || "" },
};

export const CATEGORIES = [
  { slug: "inteligencia-artificial", name: "Inteligencia Artificial", short: "IA" },
  { slug: "tecnologia", name: "Tecnología", short: "Tecnología" },
  { slug: "ciberseguridad", name: "Ciberseguridad", short: "Ciberseguridad" },
  { slug: "big-tech", name: "Big Tech", short: "Big Tech" },
  { slug: "gadgets", name: "Gadgets y Dispositivos", short: "Gadgets" },
  { slug: "software", name: "Software y Apps", short: "Software" },
  { slug: "startups", name: "Startups y Negocios", short: "Startups" },
  { slug: "robotica", name: "Robótica", short: "Robótica" },
  { slug: "gaming", name: "Gaming", short: "Gaming" },
  { slug: "espacio-ciencia", name: "Espacio y Ciencia", short: "Espacio" },
  { slug: "telecomunicaciones", name: "Telecomunicaciones", short: "Telecom" },
  { slug: "blockchain-fintech", name: "Blockchain y Fintech", short: "Fintech" },
] as const;

export const NAV = [
  { href: "/", label: "Inicio" },
  { href: "/ultimas", label: "Últimas noticias" },
  { href: "/categoria/inteligencia-artificial", label: "Inteligencia Artificial" },
  { href: "/categoria/ciberseguridad", label: "Ciberseguridad" },
  { href: "/categoria/big-tech", label: "Empresas" },
  { href: "/categoria/tecnologia", label: "Innovación" },
  { href: "/radar", label: "Tendencias" },
];

export function categoryName(slug: string) {
  return CATEGORIES.find((c) => c.slug === slug)?.name ?? slug;
}
