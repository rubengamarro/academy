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

## Empezar aquí: el tutor jefe

```bash
python scripts/start.py --language English --level B1
python scripts/start.py --voice          # las conversaciones serán por voz
```

El **tutor jefe (orquestador)** te habla en español, mira tu progreso y decide qué actividad
lanzar: conversación, ejercicios de gramática o corrección de un writing. Pídeselo con tus
palabras ("¿qué me recomiendas?", "quiero 3 ejercicios de artículos", "corrígeme
examples/b2_essay.txt para el B2"). En pantalla verás cada herramienta que usa (🔧). Dentro de
una actividad, `/salir` te devuelve con el tutor jefe; fuera, termina la sesión.

Cómo funciona: es un **bucle de agente**. El modelo recibe la conversación y la lista de
herramientas; si pide una, el código la ejecuta y le devuelve el resultado, y repite hasta que
responde con texto (máximo 6 pasos). Las herramientas están en `src/academia/tools.py`.

Cada actividad también se puede lanzar directamente con su script, como se explica abajo.

## Conversar con el tutor

```bash
python scripts/chat.py --language English --level B1
```

El tutor habla solo en el idioma elegido, adapta el vocabulario al nivel (A1–C2) y termina cada
respuesta con una pregunta. Comandos dentro del chat: `/reiniciar` (empezar de cero) y `/salir`.

### Modo voz

```bash
pip install -e ".[voice]"                 # una sola vez
python scripts/check_voice.py --play      # comprueba altavoces, Piper y Whisper
python scripts/chat.py --voice            # pulsa Enter para hablar, Enter para terminar
python scripts/chat.py --voice --slow     # el tutor habla más despacio
```

Todo es local y gratis: **faster-whisper** convierte tu voz en texto y **Piper** pone voz al
tutor. La primera vez se descargan los modelos (~500 MB de Whisper en la caché de Hugging Face
y ~60 MB por voz en `data/voices/`). En modo voz también puedes seguir escribiendo.
Whisper está configurado para respetar tus errores al transcribir, para que el analista los vea.

### Informe de fin de sesión

Al salir, un **subagente analista** revisa cada mensaje que has escrito y genera un informe con:
resumen, puntos fuertes, qué practicar, errores por tipo y cada corrección explicada. Se muestra en
la terminal y se guarda en `reports/` como Markdown.

Opciones: `--native-language Spanish` (idioma de las explicaciones) y `--no-report` (salir sin
informe). En CPU el análisis tarda unos 30 s por mensaje.

## Corregir un writing de examen

```bash
python scripts/evaluate_writing.py --list
python scripts/evaluate_writing.py examples/b2_essay.txt --exam exam-b2-first-writing --task-file examples/b2_essay_task.txt
```

Un **subagente examinador** puntúa el texto con la rúbrica del examen (B2 First, C1 Advanced o
IELTS Task 2), comenta cada criterio y calcula la nota final. La corrección se guarda en `reports/`.

## Gramática a tu medida

```bash
python scripts/grammar.py                       # practica lo que más fallas
python scripts/grammar.py --category article    # o elige una categoría
```

Un **subagente de gramática** crea ejercicios de opción múltiple sobre tu punto débil: la
categoría en la que más errores has cometido en el chat. Usa como inspiración tus propios
errores recientes. Respondes con la letra (a, b, c) o con la palabra, y el resultado se guarda.

## Tu progreso

```bash
python scripts/progress.py --language English
```

Todo lo que haces (sesiones de chat, errores, ejercicios de gramática y correcciones de
writing) se guarda en una base de datos SQLite (`data/academia.db`, configurable con `DB_PATH`).

## Skills

Las skills viven en `skills/`: cada carpeta tiene un `SKILL.md` (nombre, descripción e
instrucciones) y sus datos (`taxonomy.toml`, `rubric.toml`).

| Skill | Para qué |
|---|---|
| `error-taxonomy` | Categorías de errores que usa el analista y el informe |
| `exam-b2-first-writing` | Rúbrica de Cambridge B2 First (4 criterios, 0-5) |
| `exam-c1-advanced-writing` | Rúbrica de Cambridge C1 Advanced (4 criterios, 0-5) |
| `exam-ielts-writing-task2` | Rúbrica de IELTS Writing Task 2 (4 criterios, bandas 0-9) |

Para añadir un examen nuevo basta con crear otra carpeta `skills/exam-...` con su `SKILL.md` y
`rubric.toml`; no hay que tocar código. Las rúbricas son resúmenes simplificados para practicar,
no las oficiales.

## Desarrollo

```bash
pytest
ruff format . && ruff check .
```
