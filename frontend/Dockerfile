# ==============================================================================
# AdVisor Frontend: Production Multi-Stage Dockerfile (Frontend Context)
# ==============================================================================

# Stage 1: Build Vite Production Bundle
FROM node:20-alpine AS builder

WORKDIR /app

ARG VITE_API_URL=""
ENV VITE_API_URL=${VITE_API_URL}

# Cache package dependencies
COPY package*.json ./
RUN npm ci --prefer-offline || npm install

# Copy source and build static bundle
COPY . .
RUN npm run build

# Stage 2: Serve Bundle via Nginx
FROM nginx:alpine

# Copy built distribution files to Nginx web root
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy Nginx reverse proxy configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
