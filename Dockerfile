# One image with the API and the built React app. Works on Render, Hugging Face Spaces or your laptop.
# Build: docker build -t job-hunter-agent .
# Run:   docker run -p 8000:8000 --env-file backend/.env job-hunter-agent

FROM node:22-slim AS frontend
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    FRONTEND_DIST=/app/static DATABASE_URL=sqlite:////app/data/jobhunter.db CHROMA_DIR=/app/data/chroma PORT=8000
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/ ./
COPY --from=frontend /fe/dist ./static
RUN useradd -m -u 1000 app && mkdir -p /app/data && chown -R app /app
USER app
EXPOSE 8000
# scripts/start.sh: optional demo seeding (SEED_DEMO=1), then uvicorn on $PORT with proxy headers trusted.
CMD ["sh", "scripts/start.sh"]
