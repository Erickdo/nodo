# Arquitectura

## 1. Visión general

```
                ┌───────────── Fuentes (RSS, APIs oficiales) ─────────────┐
                │ TechCrunch · Verge · Ars · BleepingComputer · HN · NASA … │
                └──────────────────────────┬────────────────────────────────┘
                                           │ conectores independientes
                                           ▼
 ┌───────────────────────────── WORKER (Python, asyncio) ─────────────────────────────┐
 │ planificador por fuente → normalizar → guardar → clasificar (reglas) → agrupar      │
 │ en historias → IA (TOP primero) → radar → puntuación TOP → publicar eventos         │
 └───────────────┬─────────────────────────────────────────────┬───────────────────────┘
                 │ SQL                                         │ pub/sub
                 ▼                                             ▼
        ┌──────────────────┐                          ┌──────────────────┐
        │  PostgreSQL 16    │◄──────── lectura ────────│     Redis 7       │
        │ datos + búsqueda  │                          │ caché, locks, SSE │
        └────────▲─────────┘                          └────────▲─────────┘
                 │                                             │
        ┌────────┴─────────────────────────────────────────────┴──────┐
        │                API (FastAPI) — REST + Server-Sent Events     │
        └────────▲─────────────────────────────────────────────────────┘
                 │ /api/*
        ┌────────┴────────┐        ┌──────────────────────────┐
        │  Caddy (HTTPS)   │◄──────│ Next.js (SSR + cliente)   │
        └─────────────────┘  /*    └──────────────────────────┘
```

## 2. Decisiones y justificación

| Decisión | Por qué |
|---|---|
| **Next.js 15 (App Router) + React 19 + TypeScript + Tailwind** | Renderizado en servidor para SEO y Core Web Vitals; páginas dinámicas con metadatos por noticia; componentes reutilizables. |
| **FastAPI (Python) asíncrono** | El trabajo es casi todo E/S (decenas de feeds, IA, BD). Python tiene el mejor ecosistema para feeds (`feedparser`) y procesamiento de texto. |
| **Worker propio con asyncio en lugar de Celery** | Las tareas son un ciclo periódico con dependencias (recopilar → agrupar → IA → puntuar). Un bucle asíncrono con lock de liderazgo en Redis es más simple, observable y suficiente para cientos de fuentes. Admite varias réplicas sin duplicar trabajo. Si en el futuro se necesitan colas distribuidas, `pipeline.py` ya separa cada etapa. |
| **Búsqueda con PostgreSQL** (tsvector + pg_trgm + unaccent) en lugar de Elasticsearch | Un servicio menos que operar. Con índices GIN responde en milisegundos con cientos de miles de artículos, soporta búsqueda sin tildes, frases, tolerancia a errores (trigramas) y filtros SQL. Se puede migrar a Meilisearch/OpenSearch si el archivo crece mucho. |
| **Server-Sent Events** en lugar de WebSockets | La comunicación es unidireccional (servidor → navegador). SSE funciona sobre HTTP normal, reconecta solo y atraviesa proxies; el cliente cae a sondeo cada 60 s si falla. |
| **Caddy** como proxy | HTTPS automático (Let's Encrypt), compresión y soporte de streaming en 15 líneas. |
| **IA intercambiable** (`AIProvider`) | Incluye Anthropic; añadir otro proveedor es implementar un método. Sin clave, todo funciona con reglas (sin resúmenes). |

## 3. Modelo de datos

- **sources**: catálogo de fuentes y su salud (último éxito, errores consecutivos, próximo turno, ETag).
- **articles**: cada pieza recopilada. Conserva **siempre** lo original: `original_title`, `original_excerpt`, `url`, `canonical_url` (única), `publisher`, `publisher_domain`, `original_language`, `published_at`, `collected_at`. Añade lo procesado: `category`, `entities`, `importance`, `title_es`, `summary_es`, `verification_status`, `search_vector`.
- **stories**: el acontecimiento deduplicado que ve el lector. Agrega artículos de varios medios; guarda `source_count`, `first_published_at`, `score`, `tier` (1-3), `is_breaking` y el desglose de la puntuación.
- **ingestion_runs**: registro de cada consulta (estado HTTP, nuevos, duración, error) para monitoreo.

Migraciones en `backend/alembic/versions/`.

## 4. Algoritmos

### Deduplicación
1. **Exacta**: URL canónica (sin parámetros de seguimiento, `www`, fragmentos).
2. **Mismo acontecimiento**: similitud de Jaccard entre tokens normalizados del titular (inglés y español, sin tildes ni palabras vacías), reforzada por entidades compartidas, dentro de una ventana de 48 h.

### Clasificación
Reglas ponderadas por categoría (siempre disponibles) → la IA, si está activa, decide la categoría final. Las fuentes especializadas aportan una pista (p. ej. BleepingComputer → Ciberseguridad).

### TOP NEWS
```
base     = 0.35·importancia + 0.25·confirmación + 0.20·credibilidad + 0.20·tendencia
frescura = 0.35 + 0.65 · 0.5^(edad / 12 h)          (edad desde la PRIMERA publicación)
score    = 100 · base · frescura                     (×0.7 si hay afirmaciones sin verificar)

TOP 1: score ≥ 60, edad ≤ 24 h y (≥3 medios o importancia ≥ 0.85) y verificada
TOP 2: score ≥ 42 y edad ≤ 48 h
TOP 3: el resto
```
- No se usan visitas ni clics, así una noticia antigua popular no puede aparecer como reciente.
- *Importancia* = 70 % valoración de la IA + 30 % heurística (entidades relevantes, verbos de alto impacto, señales de Hacker News, fuente oficial), para que la IA sola no pueda elevar una noticia menor.
- *Confirmación* = log₂(medios independientes) / log₂(5).
- *Tendencia* = intensidad en el radar de las entidades mencionadas, atenuada si tienen menos de 5 noticias.

### Radar tecnológico
Por entidad: acontecimientos en 24 h, media diaria de los 6 días anteriores, impulso = (hoy − media) / media, cobertura (suma de medios) y actividad por hora. Se ordena por `heat = n24 · (1 + ln(1+impulso)) + ln(1+cobertura)`.

### IA
- Entrada: titular, extracto, medio y fecha. Salida JSON validada: titular y resumen en español, categoría (lista cerrada), entidades, importancia, verificación e idioma.
- El prompt prohíbe añadir cifras, fechas, nombres o hechos ausentes del texto. Si la respuesta no valida, se reintenta (máx. 3) y la noticia sigue visible con su titular original.
- Solo se procesa el artículo principal de cada historia, ordenado por puntuación (el TOP primero). Además existe resumen bajo demanda con límite por minuto.

## 5. Actualización y tiempo real
- Ciclo cada 30 s: solo se consultan fuentes cuyo turno venció (10 min por defecto).
- Eventos publicados en Redis → `GET /api/v1/stream` (SSE): `new_stories`, `top_updated` (incluye si cambió la portada), `breaking`, `summaries_ready`, `radar_updated`, `status`.
- El navegador: aviso "N noticias nuevas" en el feed, refresco suave de portada y TOP, notificación visual de última hora e indicador con la hora de la última actualización.
- Caché de lecturas en Redis (30 s), invalidada en cada ciclo con cambios.

## 6. Plan por fases

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Modelo de datos, migraciones, configuración, logs | ✅ |
| 2 | Conectores RSS / HN / Guardian / premium, normalización, worker con reintentos | ✅ |
| 3 | Entidades, clasificación, deduplicación, IA, TOP, radar | ✅ |
| 4 | API REST + SSE + administración | ✅ |
| 5 | Frontend completo, SEO, accesibilidad, tema claro/oscuro | ✅ |
| 6 | Docker, documentación, pruebas | ✅ |
| Siguiente | Inglés como segundo idioma (`/en`, campos `title_en`/`summary_en`), newsletter diaria, métricas Prometheus, panel de administración web | Propuesto |

## 7. Preparación para inglés
Las categorías tienen `name_en`; los artículos guardan `original_language`; el prompt de IA está aislado en `processing/ai.py`. Añadir inglés = nuevas columnas `title_en`/`summary_en`, una segunda llamada (o salida bilingüe) y rutas `/en/...` con `hreflang`.
