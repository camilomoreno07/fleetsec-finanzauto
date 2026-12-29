FROM python:3.13.18-slim-trixie AS base
WORKDIR /srv
ENV PATH="/srv/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.14.0 && uv sync --locked --no-dev

FROM base AS test
RUN uv sync --locked
COPY app app
USER 1001:1001
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS runtime
COPY app/*.py app/
COPY app/api app/api
COPY app/security app/security
USER 1001:1001
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
