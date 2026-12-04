FROM node:24-bookworm-slim AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY . .
RUN node node_modules/@nuxt/cli/bin/nuxi.mjs build
FROM node:24-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=3100
COPY --from=builder /app/.output ./.output
USER node
EXPOSE 3100
CMD ["node",".output/server/index.mjs"]
