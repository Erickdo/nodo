FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:22-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
# Variables públicas: se incorporan al bundle en tiempo de compilación.
ARG NEXT_PUBLIC_SITE_URL=http://localhost
ARG NEXT_PUBLIC_PORTAL_NAME=NODO
ARG NEXT_PUBLIC_PORTAL_TAGLINE="The World of Technology, in Real Time."
ARG NEXT_PUBLIC_DEVELOPER_URL=
ARG NEXT_PUBLIC_API_URL=
ARG API_INTERNAL_URL=http://api:8000
ENV NEXT_PUBLIC_SITE_URL=$NEXT_PUBLIC_SITE_URL NEXT_PUBLIC_PORTAL_NAME=$NEXT_PUBLIC_PORTAL_NAME \
    NEXT_PUBLIC_PORTAL_TAGLINE=$NEXT_PUBLIC_PORTAL_TAGLINE NEXT_PUBLIC_DEVELOPER_URL=$NEXT_PUBLIC_DEVELOPER_URL \
    NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL API_INTERNAL_URL=$API_INTERNAL_URL
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-alpine AS run
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -S nodo && adduser -S nodo -G nodo
COPY --from=build --chown=nodo:nodo /app/.next/standalone ./
COPY --from=build --chown=nodo:nodo /app/.next/static ./.next/static
COPY --from=build --chown=nodo:nodo /app/public ./public
USER nodo
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD wget -qO- http://127.0.0.1:3000/robots.txt >/dev/null || exit 1
CMD ["node", "server.js"]
