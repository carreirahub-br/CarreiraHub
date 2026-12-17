#!/usr/bin/env python3
"""Script CLI para coletar vagas públicas da Gupy por categoria."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.database import BackupSessionLocal, SessionLocal
from app.modules.jobs.scraper_gupy import run_gupy_scraper


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper de vagas gerais da Gupy.")
    parser.add_argument("--limit", type=int, default=15, help="Máximo de vagas por categoria.")
    args = parser.parse_args()

    saved = run_gupy_scraper(
        SessionLocal,
        backup_session_factory=BackupSessionLocal,
        limit_per_category=args.limit,
    )
    print(f"Vagas da Gupy salvas/atualizadas: {saved}")


if __name__ == "__main__":
    main()
