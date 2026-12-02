# Despliegue en producción

## Requisitos
- Servidor Linux (VPS) con 2 vCPU y 4 GB de RAM como mínimo (Ubuntu 24.04 recomendado).
- Docker y Docker Compose v2.
- Un dominio con registros DNS `A`/`AAAA` apuntando al servidor.
- Puertos 80 y 443 abiertos.

## Pasos

```bash
# 1. Instalar Docker
curl -fsSL https://get.docker.com | sh

# 2. Copiar el proyecto al servidor
git clone https://github.com/Erickdo/nodo.git && cd nodo

# 3. Configurar
cp .env.example .env
nano .env
```

Valores imprescindibles en `.env`:

| Variable | Valor |
|---|---|
| `SITE_ADDRESS` | tu dominio, p. ej. `nodo.com` (Caddy obtiene HTTPS solo) |
| `PUBLIC_SITE_URL` | `https://nodo.com` |
| `CORS_ORIGINS` | `https://nodo.com` |
| `POSTGRES_PASSWORD` | contraseña larga y aleatoria |
| `ADMIN_TOKEN` | `openssl rand -hex 32` |
| `ANTHROPIC_API_KEY` | para resúmenes en español |
| `USER_AGENT` | `NodoNewsBot/1.0 (+https://nodo.com/fuentes)` |

```bash
# 4. Arrancar
docker compose up -d --build

# 5. Verificar
docker compose ps
curl https://nodo.com/health
curl https://nodo.com/api/v1/status
```

> `PUBLIC_SITE_URL` y `PORTAL_NAME` se incorporan al frontend al compilar: si los cambias, ejecuta `docker compose up -d --build web`.

## Actualizar a una nueva versión
**Desde el portal:** `/admin` → Actualizaciones → **Actualizar**. Hace copia de seguridad, descarga, compila, migra, reinicia y vuelve atrás sola si algo falla.

**Manual** (equivalente):
```bash
git pull
docker compose up -d --build
```

> El servicio `updater` monta el socket de Docker (control total de Docker en el servidor). Solo atiende peticiones que llegan con el `ADMIN_TOKEN`; usa un token largo y no compartas el panel. Si no quieres actualizaciones desde el portal: `docker compose stop updater`.
>
> Las migraciones se aplican antes de reiniciar la API: escríbelas para que sean compatibles con la versión anterior (añadir columnas, no renombrar ni borrar en el mismo paso).

## Cambiar la contraseña de la base de datos
PostgreSQL guarda la contraseña la primera vez que arranca. Si cambias `POSTGRES_PASSWORD` en `.env` después:
- **Instalación nueva, sin noticias que conservar:** `docker compose down -v` y `docker compose up -d` (borra la base de datos vacía y la crea con la nueva contraseña).
- **Con datos:** `docker compose exec db psql -U nodo -c "ALTER USER nodo PASSWORD 'NuevaClave';"` y después `docker compose up -d`.

## Copias de seguridad
```bash
# Copia diaria (añádela a cron)
docker compose exec -T db pg_dump -U nodo -Fc nodo > backup-$(date +%F).dump
# Restaurar
docker compose exec -T db pg_restore -U nodo -d nodo --clean < backup-AAAA-MM-DD.dump
```

## Monitoreo
- **Salud**: `GET /health` (BD + Redis); healthchecks de Docker en api, web, db y redis.
- **Fuentes**: `GET /api/v1/sources` y la página `/fuentes`.
- **Ejecuciones**: `GET /api/v1/admin/runs` con cabecera `X-Admin-Token`.
- **Logs**: JSON estructurado en todos los servicios (`docker compose logs -f api worker`), con rotación configurada (20 MB × 5). Se pueden enviar a Loki, Datadog o CloudWatch con su driver de logging.
- Alerta recomendada: si `sources_failing` en `/api/v1/status` supera la mitad de `sources_enabled`, o si `last_update` tiene más de 30 minutos.

## Escalado
- **API**: `docker compose up -d --scale api=3` (Caddy reparte la carga).
- **Worker**: puede tener varias réplicas; solo una ejerce de líder gracias al lock de Redis (las demás quedan de reserva).
- **PostgreSQL**: para mucho tráfico, usa un servicio gestionado (RDS, Cloud SQL, Neon) y cambia `DATABASE_URL`.
- **CDN**: coloca Cloudflare delante; las páginas públicas toleran caché corta y `/api/v1/stream` debe excluirse de la caché.

## Administración
```bash
TOKEN=...   # tu ADMIN_TOKEN
curl -X POST https://nodo.com/api/v1/admin/refresh -H "X-Admin-Token: $TOKEN"              # ciclo inmediato
curl -X PATCH https://nodo.com/api/v1/admin/sources/techradar -H "X-Admin-Token: $TOKEN" \
     -H "Content-Type: application/json" -d '{"enabled": false}'                          # desactivar una fuente
```

## Seguridad
- Credenciales solo en `.env` (excluido de git y de las imágenes Docker).
- Contenedores sin root; PostgreSQL y Redis no se exponen fuera de la red de Docker.
- Cabeceras de seguridad en Next.js, API y Caddy; HTTPS automático con Caddy (puedes añadir HSTS en el Caddyfile una vez confirmado el dominio).
- Endpoints de administración (`/admin`, `/api/v1/admin/*`) protegidos por token; límite por minuto en los resúmenes bajo demanda.
