#!/usr/bin/env bash
# Instala la última versión publicada en GitHub.
#  1. Copia de seguridad de la base de datos
#  2. Descarga el código (git fetch + reset a origin/<rama>; .env y backups no se tocan)
#  3. Compila las imágenes nuevas (si falla, los servicios actuales siguen funcionando)
#  4. Aplica migraciones y reinicia api, worker, web y caddy
#  5. Comprueba la salud de la API; si falla, vuelve a la versión anterior
set -uo pipefail
R="redis-cli -h ${REDIS_HOST:-redis} --raw"
BRANCH="${UPDATE_BRANCH:-main}"
REPO_URL="${UPDATE_REPO_URL:-https://github.com/${UPDATE_REPO}.git}"
SERVICES="migrate api worker web caddy"
STARTED="$(date -u +%FT%TZ)"
TARGET="$(echo "${1:-}" | sed -n 's/.*"target_version": *"\([^"]*\)".*/\1/p')"

log()    { echo "[updater] $*"; $R RPUSH nodo:update:log "$(date +%H:%M:%S)  $*" >/dev/null; }
status() { $R SET nodo:update:status "{\"status\":\"$1\",\"target_version\":\"${TARGET}\",\"started_at\":\"${STARTED}\",\"finished_at\":\"$( [ "$1" = running ] && echo "" || date -u +%FT%TZ)\",\"message\":\"$2\"}" >/dev/null; }
run()    { "$@" 2>&1 | while IFS= read -r line; do log "  $line"; done; return "${PIPESTATUS[0]}"; }

cd "${REPO_DIR:-/repo}" || exit 1
status running "Iniciando actualización"
log "Actualización iniciada${TARGET:+ → versión $TARGET}"

# --- Repositorio (si se instaló desde un .zip, se convierte en repositorio git) ---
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
if docker compose exec -T db pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > "$BK" 2>/dev/null && [ -s "$BK" ]; then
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
NEW_VERSION="$(cat VERSION)"
log "Versión instalada: $PREV_VERSION → nueva: $NEW_VERSION"

rollback() {
  log "ERROR: $1"
  if [ -n "$PREV" ]; then
    log "Volviendo a la versión anterior ($PREV_VERSION)"
    run git reset --hard "$PREV"
    run docker compose build $SERVICES && run docker compose up -d --no-deps api worker web caddy
    status rolled_back "$1. Se restauró la versión $PREV_VERSION"
  else
    status failed "$1"
  fi
  exit 1
}

# --- 3. Compilar ---
log "Compilando imágenes (puede tardar unos minutos)"
run docker compose build $SERVICES || rollback "La compilación falló"

# --- 4. Migraciones y reinicio ---
log "Aplicando migraciones de base de datos"
run docker compose run --rm migrate || rollback "Las migraciones fallaron"
log "Reiniciando servicios"
run docker compose up -d --no-deps --remove-orphans api worker web caddy || rollback "No se pudieron reiniciar los servicios"

# --- 5. Comprobación de salud ---
log "Comprobando que la API responde"
for i in $(seq 1 45); do
  if docker compose exec -T api python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status==200 else 1)" >/dev/null 2>&1; then
    log "Actualización completada: versión $NEW_VERSION en funcionamiento"
    $R DEL nodo:update:check >/dev/null
    status success "Versión $NEW_VERSION instalada"
    docker image prune -f >/dev/null 2>&1
    exit 0
  fi
  sleep 2
done
rollback "La API no respondió tras la actualización"
