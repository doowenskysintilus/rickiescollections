FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN groupadd --system app && useradd --system --gid app --home-dir /app app

COPY requirements/base.txt requirements/base.txt
RUN pip install --requirement requirements/base.txt

FROM base AS development
COPY requirements/dev.txt requirements/dev.txt
RUN pip install --requirement requirements/dev.txt
COPY --chown=app:app . .
USER app
EXPOSE 5000
CMD ["python", "-m", "flask", "--app", "app.main:create_app", "run", "--host=0.0.0.0", "--port=5000"]

FROM base AS production
COPY --chown=app:app . .
USER app
EXPOSE 8000
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "2", "--timeout", "60", "--access-logfile", "-", "--error-logfile", "-", "app.main:create_app()"]
