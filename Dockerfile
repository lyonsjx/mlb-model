FROM node:22-slim AS frontend-builder

WORKDIR /app/webapp/frontend

COPY webapp/frontend/package*.json ./
RUN npm ci

COPY webapp/frontend ./
RUN npm run build


FROM python:3.12-slim AS app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_DEFAULT_TIMEOUT=120
ENV PIP_RETRIES=8

WORKDIR /app

COPY requirements.txt ./
RUN grep -v '^pybaseball==' requirements.txt > /tmp/requirements-without-pybaseball.txt \
  && pip install --no-cache-dir --retries 8 --timeout 120 -r /tmp/requirements-without-pybaseball.txt \
  && pip install --no-cache-dir --retries 8 --timeout 120 --no-deps pybaseball==2.2.7

ARG GIT_COMMIT_SHA=unknown
ENV GIT_COMMIT_SHA=$GIT_COMMIT_SHA

COPY . .
COPY --from=frontend-builder /app/webapp/frontend/dist ./webapp/frontend/dist
RUN mkdir -p data reports \
  && if [ -d seed/data ]; then cp -R seed/data/. data/; fi \
  && if [ -d seed/reports ]; then cp -R seed/reports/. reports/; fi

CMD ["sh", "-c", "exec uvicorn webapp.backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
