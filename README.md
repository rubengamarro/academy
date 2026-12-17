# Academia 🦊

Academia de idiomas con agentes de IA: hablas por voz con personajes, escribes y te subrayan los
errores, haces ejercicios a tu medida y simulacros de examen, todo con mascotas, XP, rachas y
logros. Proyecto piloto para aprender a diseñar agentes, subagentes y skills.

Por defecto todo funciona **en local y gratis**: el modelo (`qwen3:8b`) corre en
[Ollama](https://ollama.com), la voz con faster-whisper y Piper, y el código usa el SDK oficial
`anthropic`. Si tu ordenador no tiene GPU y va lento, puedes usar la **API de Claude** (de pago, por
uso) cambiando `LLM_PROVIDER`, `LLM_API_KEY` y `LLM_MODEL` en el `.env`: mira `.env.example`, que
explica las opciones y su coste aproximado. Las reglas de cada modelo están en `src/academia/llm.py`.

## Arrancar la academia (Docker)

```bash
docker compose up -d --build
docker compose exec ollama ollama pull qwen3:8b     # solo la primera vez (~5 GB)
```

Abre **http://localhost:8080**. La documentación de la API está en http://localhost:8000/docs.

La primera vez que uses la voz se descargan los modelos de Whisper (~500 MB) y de la voz de cada
idioma (~60 MB); se guardan en el volumen `academia_data` junto con la base de datos.

> En CPU el modelo es lento: una respuesta del tutor tarda 10-30 s y un informe o un simulacro,
> unos minutos. La web enseña en todo momento qué está pasando.

## La web

| Apartado | Qué hace |
|---|---|
| 🏠 **Inicio** | Félix 🦊, el tutor jefe (el orquestador), mira tu progreso y te recomienda qué practicar con un botón para ir directo. XP, nivel, racha, objetivo diario y logros. |
| 🎙️ **Speaking** | Conversaciones por voz (o texto) con personajes (camarero, entrevistador, médica...) o charla libre con la mascota del idioma. Al terminar, informe de errores. |
| ✍️ **Writing** | Escritura libre con cada error subrayado y explicado, y modo examen (B2 First, C1 Advanced, IELTS) con nota por criterios. |
| 🎓 **Exámenes y ejercicios** | Ejercicios de gramática sobre tus puntos débiles (tus errores reales) y simulacros por nivel A1-C2 corregidos en el servidor. |

Idiomas y mascotas: 🇬🇧 inglés (Winston, bulldog) · 🇪🇸 español (Ferdinando, toro) · 🇫🇷 francés
(Gaston, gallo) · 🇩🇪 alemán (Fritz, perro salchicha) · 🇮🇹 italiano (Luna, loba) · 🇵🇹 portugués
(Tico, tucán) · 🇨🇳 chino (Bao, panda) · catalán (Pere, burro catalán). Varios perfiles por equipo.

## Desarrollo en local (con recarga automática)

```bash
docker compose up -d ollama                 # solo el modelo
python -m venv .venv
.venv\Scripts\activate                      # Linux/Mac: source .venv/bin/activate
pip install -e ".[dev,api,voice]"
copy .env.example .env                      # Linux/Mac: cp .env.example .env

uvicorn academia.api.app:create_app --factory --reload     # API en :8000
cd web && npm install && npm run dev                       # web en :5173
```

Abre http://localhost:5173 (Vite reenvía `/api` a la API).

## Arquitectura

```
web (React + Vite + Tailwind + Motion)
   │  /api
   ▼
API (FastAPI) ── jobs en segundo plano para lo lento (informes, correcciones, simulacros)
   │
   ├─ Orquestador (Félix): bucle de agente con herramientas
   │     get_progress · list_exams · open_activity (botones en la web)
   ├─ Subagentes: conversación (personajes) · analista · examinador · gramática · simulacros
   ├─ Skills (skills/): taxonomía de errores · rúbricas y enunciados de examen · personajes
   ├─ SQLite: perfiles, XP, logros, sesiones, errores, ejercicios, writings, simulacros
   └─ Voz: Whisper (voz → texto) y Piper (texto → voz)
          │
          ▼
   Ollama (qwen3:8b) vía SDK de Anthropic
```

## Scripts de terminal

Las fases anteriores siguen funcionando desde la terminal:

```bash
python scripts/check_llm.py                 # ¿responde el modelo?
python scripts/check_voice.py --play        # ¿funciona la voz?
python scripts/start.py                     # el tutor jefe (orquestador) en la terminal
python scripts/chat.py --voice              # conversación + informe
python scripts/grammar.py                   # ejercicios sobre tu punto débil
python scripts/evaluate_writing.py examples/b2_essay.txt --exam exam-b2-first-writing --task-file examples/b2_essay_task.txt
python scripts/progress.py                  # tu progreso
```

## Skills

Cada carpeta de `skills/` tiene un `SKILL.md` (nombre, descripción e instrucciones) y sus datos.

| Skill | Para qué |
|---|---|
| `error-taxonomy` | Categorías de errores que usan el analista, los informes y la gramática |
| `characters` | Personajes de speaking y temas de conversación libre |
| `exam-b2-first-writing` | Rúbrica y enunciados de Cambridge B2 First (4 criterios, 0-5) |
| `exam-c1-advanced-writing` | Rúbrica y enunciados de Cambridge C1 Advanced (4 criterios, 0-5) |
| `exam-ielts-writing-task2` | Rúbrica y enunciados de IELTS Writing Task 2 (bandas 0-9) |

Para añadir un examen o un personaje basta con editar estas carpetas; no hay que tocar código.
Las rúbricas son resúmenes simplificados para practicar, no las oficiales.

## Tests y formato

```bash
pytest                          # backend
ruff format . && ruff check .
cd web && npm test && npm run build   # frontend: tests + comprobación de tipos + compilación
```
