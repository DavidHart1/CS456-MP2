FROM python:3.12.16-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=secure_task_manager.container_settings

WORKDIR /app
COPY requirements.txt requirements-container.txt ./
RUN pip install --no-cache-dir -r requirements-container.txt \
    && useradd --uid 10001 --create-home app \
    && mkdir /data \
    && chown app:app /data

COPY manage.py ./
COPY secure_task_manager/ ./secure_task_manager/
COPY tasks/ ./tasks/
COPY docker/entrypoint.sh docker/healthcheck.py ./docker/
RUN chmod 755 /app/docker/entrypoint.sh

USER 10001:10001
ENTRYPOINT ["/app/docker/entrypoint.sh"]
