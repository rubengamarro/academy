"""Show your progress: sessions, frequent errors, grammar practice and writings.

Run: python scripts/progress.py --language English
"""

import argparse
import sys

from academia.config import load_settings
from academia.db import Database
from academia.progress import render_progress
from academia.taxonomy import load_error_taxonomy


def main() -> int:
    parser = argparse.ArgumentParser(description="Muestra tu progreso.")
    parser.add_argument("--language", default="English", help="Idioma.")
    args = parser.parse_args()

    settings = load_settings()
    with Database(settings.db_path) as db:
        progress = db.progress(args.language)
    print(render_progress(progress, load_error_taxonomy().labels))
    return 0


if __name__ == "__main__":
    sys.exit(main())
