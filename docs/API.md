# API v1

Documentación interactiva (OpenAPI): **`/api/docs`**.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/v1/home` | Portada completa: estado, noticia principal, última hora, TOP 10, últimas, categorías, radar |
| GET | `/api/v1/top` | TOP 10 en vivo |
| GET | `/api/v1/breaking` | Última hora |
| GET | `/api/v1/stories?category=&before=&limit=` | Feed cronológico (paginación con `before` = `published_at` del último) |
| GET | `/api/v1/stories/{slug}` | Detalle: todas las fuentes, desglose de puntuación, relacionadas |
| POST | `/api/v1/stories/{slug}/summarize` | Genera el resumen en español al momento (límite por minuto) |
| GET | `/api/v1/categories` · `/api/v1/categories/{slug}` | Categorías y sus noticias |
| GET | `/api/v1/search?q=&entity=&category=&source=&from=&to=&sort=relevance\|date&page=` | Buscador |
| GET | `/api/v1/radar` · `/api/v1/trends` | Radar tecnológico / temas en tendencia |
| GET | `/api/v1/status` | Estado: última actualización, fuentes, IA |
| GET | `/api/v1/sources` | Salud de cada fuente |
| GET | `/api/v1/sitemap` | Slugs para el sitemap |
| GET | `/api/v1/stream` | Server-Sent Events |
| POST | `/api/v1/admin/refresh` | Ciclo inmediato (`X-Admin-Token`) |
| PATCH | `/api/v1/admin/sources/{key}` | Activar/desactivar fuente (`X-Admin-Token`) |
| GET | `/api/v1/admin/runs` | Últimas ejecuciones de recopilación (`X-Admin-Token`) |
| GET | `/api/v1/admin/update?force=` | Versión instalada, última publicada en GitHub y novedades (`X-Admin-Token`) |
| POST | `/api/v1/admin/update` | Instalar la última versión (`X-Admin-Token`) |
| GET | `/api/v1/admin/update/log?start=` | Estado y registro en directo de la actualización (`X-Admin-Token`) |
| GET | `/health` | Salud de BD y Redis |

## Eventos SSE
| Evento | Datos |
|---|---|
| `hello` | conexión establecida |
| `new_stories` | `{count, ids}` |
| `top_updated` | `{top10, hero_changed}` |
| `breaking` | `{slug, title, source}` |
| `summaries_ready` | `{ids}` |
| `radar_updated` | `{}` |
| `status` | `{last_cycle_at, last_source_success_at, …}` |
