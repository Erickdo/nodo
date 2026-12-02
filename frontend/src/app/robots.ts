import type { MetadataRoute } from "next";
import { SITE } from "@/lib/site";

export default function robots(): MetadataRoute.Robots {
  return {
    // El panel (/admin) NO se menciona aquí: listarlo le diría a cualquiera dónde está.
    // Se mantiene fuera de los buscadores con la cabecera X-Robots-Tag y la etiqueta noindex de la propia página.
    rules: [{ userAgent: "*", allow: "/", disallow: ["/api/", "/buscar"] }],
    sitemap: `${SITE.url}/sitemap.xml`,
    host: SITE.url,
  };
}
