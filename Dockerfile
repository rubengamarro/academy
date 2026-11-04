# API de la academia (FastAPI + agentes + voz).
# La construye docker-compose.yml; también: docker build -t academia-api .

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Primero solo lo necesario para instalar dependencias: así Docker reutiliza
# esta capa (lenta) mientras no cambie pyproject.toml.
COPY pyproject.toml README.md ./
COPY src ./src
COPY skills ./skills

# Modo editable (-e): el código se queda en /app/src y encuentra /app/skills.
RUN pip install -e ".[api,voice]"

EXPOSE 8000
CMD ["uvicorn", "academia.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
