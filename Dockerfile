# Stage 1: build Angular
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npx ng build

# Stage 2: Python API serving the built UI (ffmpeg binary ships inside the imageio-ffmpeg wheel)
FROM python:3.12-slim
WORKDIR /srv
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=web /web/dist/socialgen/browser /srv/frontend
ENV FRONTEND_DIR=/srv/frontend DATA_DIR=/data
VOLUME /data
EXPOSE 8000
RUN useradd -m app && mkdir -p /data && chown app /data
USER app
CMD ["sh","-c","uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
