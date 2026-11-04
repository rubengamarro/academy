"""Check that the configured LLM answers. Run: python scripts/check_llm.py"""

import sys
import time

import anthropic

from academia.config import load_settings
from academia.llm import ask

PROMPT = "Say hello to a new language student in one short sentence."


def main() -> int:
    settings = load_settings()
    print(f"URL:    {settings.llm_base_url}")
    print(f"Modelo: {settings.llm_model}")
    print(f"Prompt: {PROMPT}\n")

    start = time.perf_counter()
    try:
        reply = ask(PROMPT, settings)
    except anthropic.APIConnectionError:
        print("ERROR: no hay conexión. ¿Está Ollama levantado? -> docker compose up -d")
        return 1
    except anthropic.NotFoundError:
        print(
            f"ERROR: modelo no encontrado. -> "
            f"docker compose exec ollama ollama pull {settings.llm_model}"
        )
        return 1
    except anthropic.APIError as error:
        print(f"ERROR de la API: {error}")
        return 1

    elapsed = time.perf_counter() - start
    print(f"Respuesta ({elapsed:.1f} s):\n{reply}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
