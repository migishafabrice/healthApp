# Backend image. Build from this folder, because the API imports the sibling diacare_ml package:
#   docker build -t diacare-backend .
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENVIRONMENT=staging

WORKDIR /srv/health-backend

COPY health-backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY diacare_ml /srv/diacare_ml
COPY health-backend/app ./app

RUN useradd --system --no-create-home diacare
USER diacare

EXPOSE 8000
# Secrets come from the host's environment, never from the image.
# Behind a hosting proxy, also set FORWARDED_ALLOW_IPS (see health-backend/README.md).
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
