# FREE PDF web image: build with Next.js standalone output, run as non-root.
FROM node:22-alpine AS deps
WORKDIR /app
# npm 11: node:22-alpine ships npm 10.9.x, which crashes resolving this tree
# ("Cannot read properties of null (reading 'edgesOut')").
RUN npm i -g npm@11
COPY package.json package-lock.json* ./
# scripts/ is needed here because package.json's postinstall runs copy-fonts.mjs.
COPY scripts ./scripts
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

FROM node:22-alpine AS build
WORKDIR /app
ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL \
    NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# Re-run here: the deps stage wrote public/fonts into a layer we discard.
RUN node scripts/copy-fonts.mjs && npm run build

FROM node:22-alpine AS run
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
RUN addgroup -S -g 10001 web && adduser -S -u 10001 -G web web
COPY --from=build --chown=web:web /app/public ./public
COPY --from=build --chown=web:web /app/.next/standalone ./
COPY --from=build --chown=web:web /app/.next/static ./.next/static
USER web
EXPOSE 3000
CMD ["node", "server.js"]
