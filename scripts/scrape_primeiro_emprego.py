#!/usr/bin/env python3
"""
Script CLI para coletar vagas de Jovem Aprendiz e Estágio (Gupy e Espro)
e integrá-las ao banco de dados do CarreiraHub.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.database import BackupSessionLocal, SessionLocal
from app.modules.jobs.scraper_primeiro_emprego import run_primeiro_emprego_scraper


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scraper de vagas de Jovem Aprendiz e Estágio (Gupy e Espro)."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=20,
        help="Quantidade máxima de vagas por termo na Gupy (padrão: 20).",
    )
    args = parser.parse_args()

    saved = run_primeiro_emprego_scraper(
        SessionLocal,
        backup_session_factory=BackupSessionLocal,
        limit_per_query=args.limit,
    )
    print(f"Vagas de primeiro emprego (Gupy/Espro) salvas/atualizadas: {saved}")


if __name__ == "__main__":
    main()
