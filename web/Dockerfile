# Web de la academia: se compila con Node y se sirve con nginx.

# 1) Compilar (TypeScript + Vite -> archivos estáticos en /web/dist)
FROM node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# 2) Servir: nginx entrega la web y reenvía /api al contenedor de la API
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 80
