#!/usr/bin/env bash
# Espera trabajos de actualización en Redis y los ejecuta de uno en uno.
set -u
R="redis-cli -h ${REDIS_HOST:-redis} --raw"
echo "[updater] listo; repositorio=${UPDATE_REPO:-} rama=${UPDATE_BRANCH:-main}"
# Si el contenedor se reinició en mitad de una actualización, se marca como interrumpida.
if $R GET nodo:update:status 2>/dev/null | grep -q '"status":"\(running\|queued\)"'; then
  $R SET nodo:update:status '{"status":"failed","message":"La actualización anterior se interrumpió. Puedes volver a intentarlo."}' >/dev/null
fi
while true; do
  $R SET nodo:updater:heartbeat "$(date -u +%FT%TZ)" EX 30 >/dev/null 2>&1
  JOB=$($R BLPOP nodo:update:queue 10 2>/dev/null | tail -n 1)
  if [ -n "$JOB" ] && [ "$JOB" != "nodo:update:queue" ]; then
    echo "[updater] trabajo recibido: $JOB"
    # Mantiene el latido mientras dura la actualización.
    ( while true; do $R SET nodo:updater:heartbeat "$(date -u +%FT%TZ)" EX 30 >/dev/null 2>&1; sleep 10; done ) &
    HB=$!
    # Se ejecuta desde un archivo (no por la entrada estándar) y sin entrada estándar.
    tr -d '\r' < /repo/deploy/updater/update.sh > /tmp/update.sh
    bash /tmp/update.sh "$JOB" </dev/null
    kill $HB 2>/dev/null
  fi
done
