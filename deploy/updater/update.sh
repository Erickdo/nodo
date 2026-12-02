#!/usr/bin/env bash
# Instala la última versión publicada en GitHub.
#  1. Copia de seguridad de la base de datos
#  2. Descarga el código (git fetch + reset a origin/<rama>; .env y backups no se tocan)
#     → a partir de aquí continúa con el update.sh de la versión NUEVA (por si cambió el procedimiento)
#  3. Descarga/compila las imágenes (si falla, los servicios actuales siguen funcionando)
#  4. Aplica migraciones y reinicia todos los servicios (incluidos los nuevos que traiga la versión)
#  5. Comprueba la salud de la API; si falla, vuelve a la versión anterior
set -uo pipefail
R="redis-cli -h ${REDIS_HOST:-redis} --raw"
BRANCH="${UPDATE_BRANCH:-main}"
REPO_URL="${UPDATE_REPO_URL:-https://github.com/${UPDATE_REPO}.git}"
STARTED="${NODO_STARTED:-$(date -u +%FT%TZ)}"
TARGET="$(echo "${1:-}" | sed -n 's/.*"target_version": *"\([^"]*\)".*/\1/p')"

log()      { echo "[updater] $*"; $R RPUSH nodo:update:log "$(date +%H:%M:%S)  $*" >/dev/null; }
status()   { $R SET nodo:update:status "{\"status\":\"$1\",\"target_version\":\"${TARGET}\",\"started_at\":\"${STARTED}\",\"finished_at\":\"$( [ "$1" = running ] && echo "" || date -u +%FT%TZ)\",\"message\":\"$2\"}" >/dev/null; }
# Ningún comando debe leer la entrada estándar (docker compose exec/run la consumirían).
run()      { "$@" </dev/null 2>&1 | while IFS= read -r line; do log "  $line"; done; return "${PIPESTATUS[0]}"; }
# Todos los servicios del docker-compose.yml actual, menos el propio updater y el de migraciones.
services() { docker compose config --services </dev/null 2>/dev/null | grep -vx -e updater -e migrate | tr '\n' ' '; }

cd "${REPO_DIR:-/repo}" || exit 1

if [ -z "${NODO_REEXEC:-}" ]; then
  status running "Iniciando actualización"
  log "Actualización iniciada${TARGET:+ → versión $TARGET}"

  # Si se instaló desde un .zip, la carpeta se convierte en repositorio git.
  if [ ! -d .git ]; then
    log "Preparando repositorio git"
    run git init -q && run git remote add origin "$REPO_URL"
  fi
  git remote set-url origin "$REPO_URL"
  PREV="$(git rev-parse --verify -q HEAD || echo '')"
  PREV_VERSION="$(cat VERSION 2>/dev/null || echo '?')"

  # --- 1. Copia de seguridad ---
  mkdir -p backups
  BK="backups/antes-de-actualizar-$(date +%Y%m%d-%H%M%S).dump"
  log "Copia de seguridad de la base de datos → $BK"
  if docker compose exec -T db pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" </dev/null > "$BK" 2>/dev/null && [ -s "$BK" ]; then
    log "Copia completada ($(du -h "$BK" | cut -f1))"
    ls -1t backups/antes-de-actualizar-*.dump 2>/dev/null | tail -n +6 | xargs -r rm -f   # conserva las 5 últimas
  else
    rm -f "$BK"; log "AVISO: no se pudo hacer la copia de seguridad; se continúa"
  fi

  # --- 2. Código nuevo ---
  log "Descargando código de $UPDATE_REPO ($BRANCH)"
  if ! run git fetch --depth 50 origin "$BRANCH"; then
    status failed "No se pudo descargar el código desde GitHub"; log "ERROR: fallo al descargar"; exit 1
  fi
  run git reset --hard "origin/$BRANCH"

  # Continúa con el procedimiento de la versión nueva.
  export NODO_REEXEC=1 NODO_PREV="$PREV" NODO_PREV_VERSION="$PREV_VERSION" NODO_STARTED="$STARTED"
  NEXT="$(mktemp)"; tr -d '\r' < deploy/updater/update.sh > "$NEXT"
  bash "$NEXT" "${1:-}" </dev/null; CODE=$?; rm -f "$NEXT"; exit $CODE
fi

PREV="${NODO_PREV:-}"
PREV_VERSION="${NODO_PREV_VERSION:-?}"
NEW_VERSION="$(cat VERSION)"
log "Versión instalada: $PREV_VERSION → nueva: $NEW_VERSION"

rollback() {
  log "ERROR: $1"
  if [ -n "$PREV" ]; then
    log "Volviendo a la versión anterior ($PREV_VERSION)"
    run git reset --hard "$PREV"
    local svc; svc="$(services)"
    run docker compose build $svc && run docker compose up -d --remove-orphans $svc
    status rolled_back "$1. Se restauró la versión $PREV_VERSION"
  else
    status failed "$1"
  fi
  exit 1
}

SERVICES="$(services)"
[ -z "$SERVICES" ] && rollback "No se pudo leer docker-compose.yml"

# --- 3. Imágenes ---
log "Descargando imágenes de servicios nuevos o actualizados"
run docker compose pull --ignore-buildable $SERVICES || log "AVISO: no se pudieron descargar algunas imágenes"
log "Compilando imágenes (puede tardar unos minutos)"
run docker compose build $SERVICES || rollback "La compilación falló"

# --- 4. Migraciones y reinicio ---
log "Aplicando migraciones de base de datos"
run docker compose run --rm migrate || rollback "Las migraciones fallaron"
log "Reiniciando servicios: $SERVICES"
run docker compose up -d --remove-orphans $SERVICES || rollback "No se pudieron reiniciar los servicios"

# --- 5. Comprobación de salud ---
log "Comprobando que la API responde"
for i in $(seq 1 45); do
  if docker compose exec -T api python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status==200 else 1)" </dev/null >/dev/null 2>&1; then
    log "Actualización completada: versión $NEW_VERSION en funcionamiento"
    $R DEL nodo:update:check >/dev/null
    status success "Versión $NEW_VERSION instalada"
    docker image prune -f </dev/null >/dev/null 2>&1
    exit 0
  fi
  sleep 2
done
rollback "La API no respondió tras la actualización"
