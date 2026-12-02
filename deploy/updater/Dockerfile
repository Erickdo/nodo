# Servicio de actualización: herramientas mínimas (docker compose, git, redis-cli).
# La lógica (update.sh) se lee del propio repositorio en cada ejecución, así se actualiza con él.
FROM docker:27-cli
RUN apk add --no-cache git bash redis coreutils tzdata
COPY entrypoint.sh /entrypoint.sh
RUN sed -i 's/\r$//' /entrypoint.sh && chmod +x /entrypoint.sh \
 && git config --system --add safe.directory /repo
WORKDIR /repo
ENTRYPOINT ["/entrypoint.sh"]
