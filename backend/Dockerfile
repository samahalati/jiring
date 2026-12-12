FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir "django>=5.2,<5.3" djangorestframework djangorestframework-simplejwt \
    drf-spectacular django-environ django-cors-headers django-stubs-ext celery redis httpx \
    "psycopg[binary]" gunicorn
COPY . .
RUN useradd -m app && chown -R app /app
USER app
CMD ["gunicorn", "config.wsgi", "-b", "0.0.0.0:8000", "-w", "3"]
