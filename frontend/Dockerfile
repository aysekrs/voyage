# VoyageAI frontend (Nuxt) - production imajı
# 1. aşama: derle
FROM node:22-alpine AS derleme
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# 2. aşama: sadece derlenmiş çıktı (node_modules yok, küçük imaj)
FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production \
    HOST=0.0.0.0 \
    PORT=3000
COPY --from=derleme /app/.output ./.output
USER node
EXPOSE 3000
CMD ["node", ".output/server/index.mjs"]
