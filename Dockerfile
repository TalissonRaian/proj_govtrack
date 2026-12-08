# Imagem de produção do Govtrack: painel React (build estático) + API FastAPI num único serviço.

# ---- 1. build do painel
FROM node:20.18-alpine AS painel
WORKDIR /painel
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 2. API + arquivos do painel
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FRONTEND_DIST=/app/frontend/dist
WORKDIR /app/backend
COPY backend/requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY backend/app ./app
COPY backend/etl ./etl
COPY --from=painel /painel/dist /app/frontend/dist
RUN useradd --create-home govtrack
USER govtrack
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
