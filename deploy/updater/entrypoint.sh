#!/usr/bin/env bash
# Espera trabajos de actualización en Redis y los ejecuta de uno en uno.
set -u
R="redis-cli -h ${REDIS_HOST:-redis} --raw"
echo "[updater] listo; repositorio=${UPDATE_REPO:-} rama=${UPDATE_BRANCH:-main}"
while true; do
  $R SET nodo:updater:heartbeat "$(date -u +%FT%TZ)" EX 30 >/dev/null 2>&1
  JOB=$($R BLPOP nodo:update:queue 10 2>/dev/null | tail -n 1)
  if [ -n "$JOB" ] && [ "$JOB" != "nodo:update:queue" ]; then
    echo "[updater] trabajo recibido: $JOB"
    # Mantiene el latido mientras dura la actualización.
    ( while true; do $R SET nodo:updater:heartbeat "$(date -u +%FT%TZ)" EX 30 >/dev/null 2>&1; sleep 10; done ) &
    HB=$!
    tr -d '\r' < /repo/deploy/updater/update.sh | bash -s -- "$JOB"
    kill $HB 2>/dev/null
  fi
done
