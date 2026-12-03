# Stage 1: Build the Vite React app
FROM node:22-alpine AS builder

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build

# Stage 2: Serve with Nginx
FROM nginx:alpine

COPY --from=builder /app/dist /usr/share/nginx/html
ENV AVEN_API_UPSTREAM=https://aven-server-production.up.railway.app
ENV NGINX_ENVSUBST_FILTER=^AVEN_API_UPSTREAM$
COPY nginx.conf /etc/nginx/templates/default.conf.template

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
