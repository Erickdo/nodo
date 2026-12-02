# NODO — Technology News & Intelligence

> **The World of Technology, in Real Time.**
> Portal automatizado de noticias tecnológicas en español. *Developed by NexTech 360.*

NODO descubre, recopila, deduplica, clasifica, resume y jerarquiza automáticamente las noticias tecnológicas más importantes del mundo. No depende de publicaciones manuales.

**Funciones principales**

| | |
|---|---|
| **TOP 10 en vivo** | Algoritmo de relevancia (importancia, confirmación entre fuentes, credibilidad, tendencia y actualidad). No son "las últimas", son "las más importantes". Una noticia antigua no puede volver a subir. |
| **Todo en español** | Sin claves: un traductor local y gratuito (LibreTranslate) traduce titulares y extractos. Con `ANTHROPIC_API_KEY`: la IA redacta titular y resumen en español. Las del TOP se procesan primero; si abres una sin traducir, se traduce al momento. |
| **Radar tecnológico mundial** | Empresas, tecnologías y personas que dominan la cobertura de las últimas 24 h, con impulso frente a su media de 7 días y actividad por hora. |
| **Deduplicación** | La misma noticia publicada por 5 medios aparece una sola vez como "confirmada por 5 fuentes". |
| **Actualización automática** | Worker con intervalos por fuente, reintentos y backoff; el navegador recibe los cambios por Server-Sent Events sin recargar. Se muestra siempre la hora de la última actualización (no se presenta como tiempo real si no lo es). |
| **Buscador** | Por palabra clave, empresa, persona, tecnología, categoría, fuente y fecha, ordenado por relevancia y actualidad. |
| **Transparencia** | Cada noticia conserva titular, URL, medio, idioma, fecha de publicación y de recopilación originales; las afirmaciones sin confirmar se marcan. |

## Inicio rápido (Docker)

Requisitos: Docker 24+ con Docker Compose v2.

```bash
git clone https://github.com/Erickdo/nodo.git
cd nodo
cp .env.example .env
# Edita .env: POSTGRES_PASSWORD y ADMIN_TOKEN (ANTHROPIC_API_KEY es opcional)
docker compose up -d --build
```

> Instálalo con `git clone` (no desde un .zip) para que las actualizaciones desde el portal funcionen directamente.
> Si lo instalaste desde un .zip, la primera actualización convierte la carpeta en repositorio automáticamente.

Abre **http://localhost**. El primer ciclo del worker empieza en segundos; mientras no haya noticias reales verás un estado de configuración con la salud de cada fuente (nunca se muestran noticias simuladas).

```bash
docker compose ps                 # estado de los servicios
docker compose logs -f worker     # ver la recopilación en directo
curl localhost/api/v1/status      # estado de la plataforma
curl localhost/api/v1/sources     # salud de cada fuente
```

Forzar un ciclo inmediato:

```bash
curl -X POST localhost/api/v1/admin/refresh -H "X-Admin-Token: $ADMIN_TOKEN"
```

## Actualizaciones desde el propio portal

Entra en **/admin** con tu `ADMIN_TOKEN` → **Actualizaciones**. El portal consulta la rama `main` de
[github.com/Erickdo/nodo](https://github.com/Erickdo/nodo), muestra la versión instalada, la última publicada y sus novedades, y la instala con el botón **Actualizar**.

Lo hace el servicio `updater`:
1. Copia de seguridad de la base de datos en `backups/` (conserva las 5 últimas).
2. Descarga el código nuevo (`.env` y `backups/` nunca se tocan).
3. Compila las imágenes; si falla, la versión actual sigue funcionando.
4. Aplica migraciones y reinicia api, worker, web y caddy.
5. Comprueba que la API responde; si no, **vuelve sola a la versión anterior**.

El progreso se ve en directo en el panel.

### Publicar una versión nueva
1. Sube el número en `VERSION` (p. ej. `1.2.0`).
2. Añade arriba en `CHANGELOG.md`:
   ```
   ## [1.2.0] - 2026-12-15
   - Qué cambió
   ```
3. `git commit` y `git push` a `main`. GitHub Actions ejecuta las pruebas, y el portal muestra la versión nueva en unos minutos.

## Desarrollo local sin Docker

```bash
# Backend (Python 3.12+; necesitas PostgreSQL 16 y Redis 7 en local)
cd backend
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+asyncpg://nodo:nodo@localhost:5432/nodo REDIS_URL=redis://localhost:6379/0 APP_ENV=development
alembic upgrade head
uvicorn app.main:app --reload --port 8000      # API  → http://localhost:8000/api/docs
python -m app.worker.main                       # worker (en otra terminal)

# Frontend (Node 20+)
cd frontend
npm install
API_INTERNAL_URL=http://localhost:8000 npm run dev   # → http://localhost:3000
```

## Pruebas

```bash
cd backend
createdb nodo_test                                   # base de datos de pruebas
pytest                                               # 42 pruebas: unitarias + extremo a extremo
cd ../frontend && npm run typecheck && npm run build
```

Las pruebas de integración ejecutan el ciclo real del worker (migraciones, SQL, deduplicación, IA, TOP, radar, búsqueda y API) con respuestas HTTP simuladas de los feeds y de la IA. Variables: `TEST_DATABASE_URL`, `TEST_REDIS_URL`.

## Estructura

```
nodo/
├── backend/                 FastAPI + worker (Python)
│   ├── app/
│   │   ├── api/routes.py        API REST v1 + SSE + administración
│   │   ├── ingestion/           conectores independientes (RSS, Hacker News, Guardian, premium)
│   │   ├── processing/          entidades, clasificación, deduplicación, IA, TOP, radar
│   │   ├── services/            pipeline (escritura) y queries (lectura)
│   │   ├── worker/main.py       planificador, reintentos, eventos en vivo
│   │   ├── models.py            modelo de datos
│   │   └── config.py            configuración por variables de entorno
│   ├── alembic/                 migraciones
│   └── tests/                   pruebas unitarias e integración
├── frontend/                Next.js 15 + React 19 + TypeScript + Tailwind
│   └── src/
│       ├── app/                 páginas (portada, noticia, categoría, TOP, radar, búsqueda, fuentes) + SEO
│       ├── components/          componentes reutilizables
│       └── lib/                 cliente API, tipos, formato, identidad
├── deploy/caddy/            proxy inverso + HTTPS automático
├── deploy/updater/          servicio de actualización desde el portal
├── VERSION · CHANGELOG.md   versión instalada y novedades de cada versión
├── .github/workflows/       pruebas automáticas en cada cambio
├── docker-compose.yml
├── .env.example
└── docs/                    arquitectura, fuentes, despliegue, API
```

## Documentación

- [Arquitectura, modelo de datos y algoritmos](docs/ARCHITECTURE.md)
- [Fuentes: qué se puede usar y qué requiere clave o licencia](docs/SOURCES.md)
- [Despliegue en producción](docs/DEPLOYMENT.md)
- [API](docs/API.md)
- [Seguridad](docs/SECURITY.md)

## Identidad

El nombre del portal (**NODO**), su eslogan y su enlace se configuran con `PORTAL_NAME`, `PORTAL_TAGLINE` y `PUBLIC_SITE_URL`. NexTech 360 figura únicamente como desarrollador ("Developed by NexTech 360") en el pie de página y en los metadatos de autoría.
