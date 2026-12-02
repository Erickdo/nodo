# Seguridad

## Cabeceras HTTP (en todas las respuestas)
| Cabecera | Dónde se define | Qué hace |
|---|---|---|
| `Strict-Transport-Security` | `frontend/next.config.mjs`, `backend/app/security.py`, `deploy/caddy/Caddyfile` | Obliga al navegador a usar siempre HTTPS (los navegadores la ignoran en `http://localhost`). |
| `Content-Security-Policy` | Web: `frontend/src/middleware.ts` (con *nonce* por petición). API: `backend/app/security.py` | Solo se ejecutan los scripts del propio portal; bloquea scripts inyectados, plugins, iframes y formularios hacia otros sitios. |
| `X-Frame-Options: DENY` | los tres | Nadie puede meter el portal dentro de un iframe (clickjacking). |
| `X-Content-Type-Options: nosniff` | los tres | El navegador no "adivina" tipos de archivo. |
| `Referrer-Policy: strict-origin-when-cross-origin` | los tres | Al salir a otro sitio solo se envía el dominio. |
| `Permissions-Policy` | los tres | Desactiva cámara, micrófono, ubicación, pagos, USB y sensores. |

Caddy añade las cabeceras solo si la aplicación no las envió (`?` en el Caddyfile), para cubrir también archivos estáticos.

## XSS
- React escapa todo el texto. No se inserta HTML de noticias ni de usuarios en ningún sitio: los únicos `dangerouslySetInnerHTML` son el script fijo del tema (sin datos) y el JSON-LD, que se serializa escapando `<`, `>`, `&` y separadores de línea (`frontend/src/lib/security.ts`). Por eso no hace falta DOMPurify.
- URLs externas (enlaces e imágenes de las fuentes): solo `http(s)`, validadas al recopilar (`safe_http_url` en el backend) y al mostrar (`safeUrl` en el frontend). Un `javascript:` nunca llega a un `href` ni a un `src`.
- Texto de fuentes y de la IA: sin etiquetas HTML ni caracteres de control/invisibles (`clean_text`).
- Entradas del usuario (buscador, filtros, clave del panel): limpiadas y limitadas en el navegador y validadas de nuevo en la API (longitud, formato de fecha, dominio, versión, clave de fuente).

## Panel de administración
- **Acceso por IP** (`deploy/caddy/Caddyfile`): `/admin` y `/api/v1/admin/*` solo responden a las IPs de `ADMIN_ALLOWED_IPS` (por defecto `private_ranges`: tu computadora y tu red local). Desde cualquier otra IP devuelven 404, como si no existieran.
  Para entrar desde fuera: `ADMIN_ALLOWED_IPS=private_ranges TU.IP.PUBLICA` en `.env` y `docker compose up -d caddy`. Si pones Cloudflare delante, configura `trusted_proxies` en Caddy para que vea la IP real.
- **No se anuncia**: `/admin` no aparece en `robots.txt`; se excluye de buscadores con la cabecera `X-Robots-Tag: noindex` y la etiqueta `noindex` de la página.
- Clave comparada en tiempo constante; tras 10 intentos fallidos desde una IP, bloqueo de 15 minutos (HTTP 429).
- La clave solo se guarda en `sessionStorage` (se borra al cerrar el navegador).
