# Build context MUST be the repository root (not ./frontend).
# Angular assets copy ../docs into the SPA bundle, and paths below are
# relative to that root. Examples:
#   docker build -f frontend/Dockerfile -t ivap-frontend .
#   docker compose build frontend
FROM node:20-alpine AS build

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --legacy-peer-deps

COPY frontend/ ./
COPY docs/ ../docs/
RUN npx nx build frontend --configuration production

FROM nginx:alpine AS production

COPY --from=build /app/dist/frontend/browser /usr/share/nginx/html
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
