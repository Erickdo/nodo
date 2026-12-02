import { NextResponse, type NextRequest } from "next/server";

/**
 * Content-Security-Policy con "nonce" por petición.
 *
 * Un nonce es un valor aleatorio distinto en cada carga de página: solo los <script> que lo llevan
 * (los de Next.js y los nuestros) pueden ejecutarse. Un script inyectado por un atacante no lo conoce,
 * así que el navegador lo bloquea aunque llegara a colarse en la página.
 * Va aquí (y no en next.config.mjs) porque el valor cambia en cada petición.
 */
export function middleware(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const isDev = process.env.NODE_ENV !== "production";
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "";
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "";

  const csp = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}`,
    // Tailwind genera un archivo CSS propio; 'unsafe-inline' solo cubre estilos (no ejecuta código).
    "style-src 'self' 'unsafe-inline'",
    // Las imágenes vienen de los medios originales (https).
    "img-src 'self' data: blob: https:",
    "font-src 'self' data:",
    `connect-src 'self'${apiUrl ? ` ${new URL(apiUrl).origin}` : ""}${isDev ? " ws: http://localhost:*" : ""}`,
    "media-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "frame-src 'none'",
    "worker-src 'self' blob:",
    "manifest-src 'self'",
    ...(siteUrl.startsWith("https://") ? ["upgrade-insecure-requests"] : []),
  ].join("; ");

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp); // Next.js lee el nonce de aquí y lo aplica a sus scripts

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  if (request.nextUrl.pathname.startsWith("/admin")) {
    response.headers.set("X-Robots-Tag", "noindex, nofollow, noarchive");
    response.headers.set("Cache-Control", "no-store");
  }
  return response;
}

export const config = {
  // Páginas HTML: no hace falta en archivos estáticos ni en la API (la API pone sus propias cabeceras).
  matcher: [
    {
      source: "/((?!api/|_next/static|_next/image|favicon.ico|icon.svg|robots.txt|sitemap.xml|manifest.webmanifest).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
