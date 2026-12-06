# Shared service image: builds any service under services/<name>.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

ARG SERVICE_NAME
WORKDIR /srv

COPY pyproject.toml ./
RUN pip install --no-cache-dir .

COPY packages/shared ./packages/shared
COPY services/${SERVICE_NAME} ./services/${SERVICE_NAME}

ENV PYTHONPATH=/srv/services/${SERVICE_NAME}:/srv/packages/shared:/srv

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
