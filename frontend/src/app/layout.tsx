import type { Metadata, Viewport } from "next";
import { headers } from "next/headers";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import { Footer, Header } from "@/components/Chrome";
import { JsonLd } from "@/components/JsonLd";
import { LiveProvider } from "@/components/Live";
import { api, safe } from "@/lib/api";
import { SITE } from "@/lib/site";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(SITE.url),
  title: { default: `${SITE.name} — Noticias de tecnología en tiempo real`, template: `%s · ${SITE.name}` },
  description: SITE.description,
  applicationName: SITE.name,
  alternates: { canonical: "/" },
  openGraph: { type: "website", siteName: SITE.name, locale: SITE.locale, url: SITE.url },
  twitter: { card: "summary_large_image" },
  robots: { index: true, follow: true, "max-image-preview": "large" } as Metadata["robots"],
  creator: SITE.developer.name,
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#06070a" },
    { media: "(prefers-color-scheme: light)", color: "#f5f6f8" },
  ],
  width: "device-width",
  initialScale: 1,
};

// Tema oscuro por defecto, sin parpadeo: se aplica antes de pintar.
const themeScript = `try{var t=localStorage.getItem('theme');document.documentElement.classList.toggle('dark',t!=='light')}catch(e){document.documentElement.classList.add('dark')}`;

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const status = await safe(api.status());
  const nonce = (await headers()).get("x-nonce") ?? undefined; // generado en src/middleware.ts
  return (
    <html lang="es" className={`dark ${GeistSans.variable} ${GeistMono.variable}`} suppressHydrationWarning>
      <head>
        {/* Script fijo escrito por nosotros (sin datos de usuario); lleva el nonce para que la CSP lo permita. */}
        <script nonce={nonce} dangerouslySetInnerHTML={{ __html: themeScript }} />
        <JsonLd nonce={nonce} data={{
          "@context": "https://schema.org",
          "@type": "WebSite",
          name: SITE.name,
          url: SITE.url,
          inLanguage: "es",
          potentialAction: { "@type": "SearchAction", target: `${SITE.url}/buscar?q={search_term_string}`, "query-input": "required name=search_term_string" },
        }} />
      </head>
      <body className="min-h-screen">
        <a href="#contenido" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-accent focus:px-3 focus:py-2 focus:text-white">
          Saltar al contenido
        </a>
        <LiveProvider initialStatus={status}>
          <Header />
          <main id="contenido">{children}</main>
          <Footer version={status?.version} />
        </LiveProvider>
      </body>
    </html>
  );
}
