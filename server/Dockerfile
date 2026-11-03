FROM node:22-slim

WORKDIR /app

# Install dependencies needed for any native packages if required
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy package descriptors first to take advantage of Docker layer caching
COPY package*.json ./

RUN npm ci --omit=dev

# Copy application source code
COPY . .

# Expose server port
EXPOSE 5000

ENV NODE_ENV=production
ENV PORT=5000

CMD ["node", "server.js"]
