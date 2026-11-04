# Academia

Tutor de idiomas basado en agentes de IA. Proyecto piloto para aprender a diseñar agentes, subagentes y skills.
Todo funciona en local y gratis con [Ollama](https://ollama.com) y el SDK oficial `anthropic`.

## Puesta en marcha

```bash
# 1. Levantar Ollama y descargar el modelo
docker compose up -d
docker compose exec ollama ollama pull qwen3:8b

# 2. Entorno Python
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -e ".[dev]"
copy .env.example .env          # Linux/Mac: cp .env.example .env

# 3. Comprobar que el modelo responde
python scripts/check_llm.py
```

## Conversar con el tutor

```bash
python scripts/chat.py --language English --level B1
```

El tutor habla solo en el idioma elegido, adapta el vocabulario al nivel (A1–C2) y termina cada
respuesta con una pregunta. Comandos dentro del chat: `/reiniciar` (empezar de cero) y `/salir`.

## Desarrollo

```bash
pytest
ruff format . && ruff check .
```
