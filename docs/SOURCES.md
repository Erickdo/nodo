# Fuentes de noticias

Estado revisado en diciembre de 2026. Cada fuente tiene su propio conector, intervalo y contador de errores: si una falla, las demás siguen funcionando. La salud de cada una se ve en `/fuentes` y en `GET /api/v1/sources`.

## Activas por defecto (sin clave)

| Fuente | Vía | Credibilidad | Notas |
|---|---|---|---|
| TechCrunch | RSS oficial | 0.85 | |
| The Verge | RSS oficial | 0.85 | |
| Wired | RSS oficial | 0.85 | |
| Ars Technica | RSS oficial | 0.88 | |
| MIT Technology Review | RSS oficial | 0.90 | |
| Engadget | RSS oficial | 0.80 | |
| 9to5Mac | RSS oficial | 0.78 | Pista de categoría: Big Tech |
| Android Authority | RSS oficial | 0.78 | Pista: Gadgets |
| BleepingComputer | RSS oficial | 0.88 | Pista: Ciberseguridad |
| TechRadar | RSS oficial | 0.75 | |
| CNBC Technology | RSS oficial | 0.88 | Verificar en el primer ciclo: el feed rechazó la consulta automática al revisarlo |
| Xataka | RSS oficial | 0.78 | Fuente en español |
| Hacker News | API oficial (Firebase) | 0.65 | Solo historias con ≥120 puntos; enlaza al medio original y guarda puntos/comentarios como señal |
| OpenAI News | RSS oficial | 0.90 | Fuente oficial |
| Google Blog | RSS oficial | 0.90 | Fuente oficial |
| NASA | RSS oficial | 0.95 | Fuente oficial |
| CISA Advisories | RSS oficial | 0.95 | Fuente oficial (avisos de seguridad) |

## Requieren clave o activación

| Fuente | Variable | Coste | Notas |
|---|---|---|---|
| The Guardian (Technology) | `GUARDIAN_API_KEY` | Gratuita (registro) | API oficial; revisar condiciones para uso comercial |
| Google News (Technology, Reuters y Bloomberg por sitio) | `ENABLE_GOOGLE_NEWS=true` | Gratis | Desactivado por defecto: los feeds de Google News están pensados para uso personal; revisa sus términos antes de usarlo comercialmente. Es la única vía pública para titulares de Reuters y Bloomberg. |
| NewsAPI.org | `NEWSAPI_KEY` | De pago para producción | El plan gratuito (Developer) no permite uso en producción |
| GNews.io | `GNEWS_API_KEY` | Gratis limitado / de pago | 100 consultas/día en el plan gratuito |

## No disponibles

| Fuente | Motivo |
|---|---|
| **Bing News Search API** | Microsoft la retiró el 11 de agosto de 2025; las claves existentes ya no funcionan. |
| **Reuters directo** | Dejó de publicar RSS públicos en junio de 2020. Solo mediante licencia (Reuters Connect). |
| **Bloomberg directo** | Sin RSS ni API pública; requiere licencia comercial. |

## Cómo añadir una fuente

1. RSS: añade una línea a `SOURCES` en `backend/app/ingestion/registry.py`:
   ```python
   SourceDef("mi-fuente", "Mi Fuente", "rss", "https://ejemplo.com/feed", "https://ejemplo.com", 0.8,
             category_hint="ciberseguridad")
   ```
2. API nueva: crea una clase que herede de `Connector` (ver `premium.py`), devuelve `RawItem` y regístrala en `CONNECTORS`.
3. Reinicia el worker: la fuente se sincroniza sola en la base de datos.

## Buenas prácticas aplicadas

- GET condicional (`ETag` / `If-Modified-Since`): si el feed no cambió, no se descarga de nuevo.
- `User-Agent` identificable (configúralo con la URL de tu página de fuentes).
- Intervalo mínimo de 60 s; por defecto 10 min (30 min para fuentes oficiales). Backoff exponencial ante errores (hasta 6 h) y respeto de `Retry-After`.
- Solo se guarda titular, extracto corto (≤400 caracteres), imagen declarada en el feed y enlace. Nunca se copia el artículo completo.
