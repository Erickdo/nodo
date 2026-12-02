/** @type {import('next').NextConfig} */
// Cabeceras de seguridad para todas las respuestas de la web.
// (La Content-Security-Policy se añade en src/middleware.ts porque lleva un valor aleatorio por petición.)
const securityHeaders = [
  // HSTS: el navegador solo usará HTTPS con este dominio durante 2 años (los navegadores la ignoran en http://localhost).
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains; preload" },
  // Prohíbe mostrar el portal dentro de un <iframe> de otra web (evita clickjacking).
  { key: "X-Frame-Options", value: "DENY" },
  // El navegador no "adivina" tipos de archivo: un .txt nunca se ejecutará como script.
  { key: "X-Content-Type-Options", value: "nosniff" },
  // Al salir hacia otro sitio solo se envía el dominio, no la URL completa.
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // Desactiva funciones del navegador que el portal no usa.
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=(), payment=(), usb=(), magnetometer=(), gyroscope=(), accelerometer=(), browsing-topics=()",
  },
  // Aísla la ventana del portal de las ventanas que abre o que lo abren.
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  { key: "X-DNS-Prefetch-Control", value: "off" },
];

const nextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  eslint: { ignoreDuringBuilds: true },
  experimental: { optimizePackageImports: ["@phosphor-icons/react"] },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  // En desarrollo sin proxy, /api/* se reenvía al backend.
  async rewrites() {
    const target = process.env.API_INTERNAL_URL;
    return target ? [{ source: "/api/:path*", destination: `${target}/api/:path*` }] : [];
  },
};

export default nextConfig;
