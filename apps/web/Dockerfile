# The website for "python scripts/dev.py public". Development uses "npm run dev" instead.
FROM node:22-alpine AS build
WORKDIR /srv
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Empty: the API is on the same address as the website.
RUN VITE_API_URL= npm run build

FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /srv/dist /srv
