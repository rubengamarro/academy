"""Measure the analyst against hand-labelled sentences.

Run: python scripts/eval_analyst.py [--batch-size 5] [--limit 10]

Guarda el resultado en reports/evals/ (con fecha y modelo) para comparar versiones:
cambia un prompt, vuelve a ejecutarlo y mira si suben el recall y la precisión.
"""

import argparse
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from academia.agents.analyst import BATCH_SIZE, AnalystAgent
from academia.config import load_settings
from academia.evaluation import load_suite, score, to_markdown
from academia.llm import LLMClient

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--suite", default=str(ROOT / "evals" / "analyst.toml"))
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--limit", type=int, default=0, help="solo las N primeras frases")
    parser.add_argument("--model", default="", help="otro modelo distinto al del .env")
    args = parser.parse_args()

    settings = load_settings()
    if args.model:
        settings = replace(settings, llm_model=args.model)
    suite = load_suite(args.suite)
    cases = suite.cases[: args.limit] if args.limit else suite.cases
    analyst = AnalystAgent(
        LLMClient(settings),
        language=suite.language,
        level=suite.level,
        native_language=suite.native_language,
        batch_size=args.batch_size,
    )

    print(f"Modelo: {settings.llm_model} · {len(cases)} frases · lotes de {args.batch_size}")
    start = time.perf_counter()
    predictions = analyst.analyze_all(
        [case.text for case in cases],
        on_progress=lambda done, total: print(f"  {done}/{total} frases...", flush=True),
    )
    elapsed = time.perf_counter() - start
    result = score(cases, predictions)

    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    model_name = settings.llm_model.replace(":", "-").replace("/", "-")
    report = to_markdown(
        result,
        title=f"Eval del analista · {stamp}",
        details={
            "Modelo": settings.llm_model,
            "Frases": str(len(cases)),
            "Lotes de": str(args.batch_size),
            "Tiempo total": f"{elapsed:.0f} s ({elapsed / max(len(cases), 1):.1f} s por frase)",
        },
    )
    out = ROOT / "reports" / "evals" / f"{stamp}_{model_name}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")

    print(
        f"\nRecall {result.recall:.0%} · Precisión {result.precision:.0%} · "
        f"Categoría {result.category_accuracy:.0%} · {elapsed:.0f} s"
    )
    print(f"Informe: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
