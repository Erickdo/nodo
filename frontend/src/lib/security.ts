/**
 * Utilidades de seguridad del frontend (protección contra XSS).
 *
 * React ya escapa todo el texto que se muestra con {variable}. Los riesgos que quedan son:
 *  - URLs que vienen de fuentes externas (enlaces e imágenes): una URL "javascript:..." ejecutaría código.
 *  - Bloques <script> que insertamos nosotros (JSON-LD para SEO).
 *  - Texto que escribe el usuario (buscador, clave del panel): se limpia y se limita antes de usarlo.
 */

/** Devuelve la URL solo si es http(s) absoluta; cualquier otro esquema (javascript:, data:, vbscript:…) se descarta. */
export function safeUrl(value: string | null | undefined): string | undefined {
  if (!value || typeof value !== "string") return undefined;
  try {
    const url = new URL(value.trim());
    return url.protocol === "https:" || url.protocol === "http:" ? url.toString() : undefined;
  } catch {
    return undefined;
  }
}

const LINE_SEP = new RegExp("\\u2028", "g");
const PARA_SEP = new RegExp("\\u2029", "g");

/** Serializa JSON para incrustarlo en <script type="application/ld+json"> sin que pueda cerrar la etiqueta. */
export function safeJsonForScript(data: unknown): string {
  return JSON.stringify(data)
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026")
    .replace(LINE_SEP, "\\u2028")
    .replace(PARA_SEP, "\\u2029");
}

/** Limpia texto escrito por el usuario: quita caracteres de control y etiquetas, recorta espacios y longitud. */
export function cleanInput(value: string | null | undefined, maxLength = 200): string {
  if (!value) return "";
  return value
    .replace(/[\u0000-\u001F\u007F]/g, " ")
    .replace(/<[^>]*>/g, "")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, maxLength);
}

/** Fechas del buscador: solo AAAA-MM-DD válidas. */
export function cleanDate(value: string | null | undefined): string | undefined {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return undefined;
  return Number.isNaN(Date.parse(`${value}T00:00:00Z`)) ? undefined : value;
}

/** La clave del panel: 16-128 caracteres alfanuméricos, guion o guion bajo. */
export const ADMIN_TOKEN_PATTERN = /^[A-Za-z0-9_-]{16,128}$/;
