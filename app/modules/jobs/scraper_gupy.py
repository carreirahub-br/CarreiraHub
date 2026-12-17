"""
Scraper de vagas gerais da Gupy (por categoria/palavras-chave, semelhante ao do LinkedIn).
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from bs4 import BeautifulSoup

from app.modules.jobs.scraper import infer_category, infer_contract_type, save_scraped_jobs

logger = logging.getLogger(__name__)

GUPY_API_URL = "https://portal.api.gupy.io/api/v1/jobs"

CATEGORY_DEFAULT_KEYWORDS = {
    "tecnologia": "desenvolvedor",
    "marketing": "marketing digital",
    "financeiro": "analista financeiro",
    "administracao": "assistente administrativo",
    "engenharia": "engenheiro",
    "saude": "enfermagem",
    "logistica": "analista de logistica",
    "atendimento": "suporte atendimento",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


def fetch_gupy_jobs(
    keywords: str,
    limit: int = 15,
    timeout: float = 15.0,
) -> list[dict[str, Any]]:
    """Busca vagas públicas na API da Gupy por palavra-chave."""
    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    with httpx.Client(timeout=timeout, headers=HEADERS, follow_redirects=True) as client:
        try:
            resp = client.get(
                GUPY_API_URL,
                params={"jobName": keywords, "limit": limit, "offset": 0},
            )
            if resp.status_code >= 400:
                logger.warning("Gupy retornou HTTP %s para '%s'", resp.status_code, keywords)
                return results
            data = resp.json()
        except Exception as exc:
            logger.warning("Erro ao consultar Gupy para '%s': %s", keywords, exc)
            return results

        for item in data.get("data", []):
            job_url = (item.get("jobUrl") or "").strip()
            title = (item.get("name") or "").strip()
            if not job_url or not title or job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            company = (item.get("careerPageName") or "Empresa via Gupy").strip()
            city = (item.get("city") or "").strip()
            state = (item.get("state") or "").strip()
            is_remote = bool(item.get("isRemoteWork"))
            workplace = "Remoto" if is_remote else "Presencial"
            location = ", ".join(p for p in (city, state) if p) or "Brasil"
            if is_remote and location == "Brasil":
                location = "Remoto"

            description = (item.get("description") or "").strip()
            if description:
                description = BeautifulSoup(description, "html.parser").get_text(" ", strip=True)
            if not description:
                description = f"Vaga de {title} na {company}. Candidate-se diretamente pela Gupy."

            results.append(
                {
                    "title": title[:180],
                    "company_name": company[:140],
                    "location": location[:140],
                    "workplace_type": workplace,
                    "contract_type": infer_contract_type(title, description),
                    "category": infer_category(title, description),
                    "description": description[:4000],
                    "external_url": job_url,
                    "source": "gupy",
                }
            )
    return results


def run_gupy_scraper(
    db_session_factory,
    backup_session_factory=None,
    limit_per_category: int = 15,
) -> int:
    """Coleta vagas gerais da Gupy para todas as categorias e salva no banco."""
    all_jobs: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for kw in CATEGORY_DEFAULT_KEYWORDS.values():
        for job in fetch_gupy_jobs(kw, limit=limit_per_category):
            if job["external_url"] not in seen_urls:
                seen_urls.add(job["external_url"])
                all_jobs.append(job)
    if not all_jobs:
        return 0
    return save_scraped_jobs(all_jobs, db_session_factory, backup_session_factory=backup_session_factory)
