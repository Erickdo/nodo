import { safeJsonForScript } from "@/lib/security";

/** Datos estructurados para buscadores. No es código ejecutable (type="application/ld+json"),
 *  y se escapan <, >, & y separadores de línea para que ningún texto de una noticia pueda cerrar la etiqueta. */
export function JsonLd({ data, nonce }: { data: Record<string, unknown>; nonce?: string }) {
  return <script type="application/ld+json" nonce={nonce} dangerouslySetInnerHTML={{ __html: safeJsonForScript(data) }} />;
}
