# ============================================================================
# Manufacturer Frontend production image (multi-stage)
# Build context: thesis/manufacturer_client/frontend/manufacturer
#
# 兩階段: 1) node build (vite production)  2) nginx 載入 dist 至
# /usr/share/nginx/manufacturer-html (與 nginx.yaml sidecar mount 一致)
# - 最終 image 不含 node_modules
# - 不帶任何 secret; 憑證一律 volume 注入
# ============================================================================

# ---------- Stage 1: build ----------
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# ---------- Stage 2: serve (nginx static) ----------
FROM nginx:1.27-alpine
# dist 放入 /usr/share/nginx/manufacturer-html, 與 compose nginx 靜態根一致
COPY --from=build /app/dist /usr/share/nginx/manufacturer-html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
