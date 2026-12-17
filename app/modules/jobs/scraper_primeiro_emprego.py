"""
Scraper de vagas de Primeiro Emprego (Jovem Aprendiz e Estágio)
via Gupy (API pública) e Espro.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from bs4 import BeautifulSoup

from app.modules.jobs.scraper import infer_category, save_scraped_jobs

logger = logging.getLogger(__name__)

GUPY_API_URL = "https://portal.api.gupy.io/api/v1/jobs"
ESPRO_URLS = (
    "https://www.espro.org.br/vagas/",
    "https://www.espro.org.br/vagas-jovem-aprendiz/",
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}


def _infer_primeiro_emprego_contract(title: str, default: str = "Estágio") -> str:
    lower = title.lower()
    if "aprendiz" in lower:
        return "Aprendiz"
    if "estágio" in lower or "estagio" in lower or "intern" in lower:
        return "Estágio"
    return default


def fetch_gupy_jobs(
    queries: tuple[str, ...] = ("jovem aprendiz", "estágio"),
    limit_per_query: int = 20,
    timeout: float = 15.0,
) -> list[dict[str, Any]]:
    """Busca vagas públicas de aprendiz e estágio na API pública da Gupy."""
    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    with httpx.Client(timeout=timeout, headers=HEADERS, follow_redirects=True) as client:
        for query in queries:
            try:
                resp = client.get(
                    GUPY_API_URL,
                    params={"jobName": query, "limit": limit_per_query, "offset": 0},
                )
                if resp.status_code >= 400:
                    logger.warning("Gupy retornou HTTP %s para '%s'", resp.status_code, query)
                    continue
                data = resp.json()
            except Exception as exc:
                logger.warning("Erro ao consultar Gupy para '%s': %s", query, exc)
                continue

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

                contract_type = _infer_primeiro_emprego_contract(
                    title,
                    default="Aprendiz" if "aprendiz" in query.lower() else "Estágio",
                )
                results.append(
                    {
                        "title": title[:180],
                        "company_name": company[:140],
                        "location": location[:140],
                        "workplace_type": workplace,
                        "contract_type": contract_type,
                        "category": infer_category(title, description),
                        "description": description[:4000],
                        "external_url": job_url,
                        "source": "gupy",
                    }
                )
    return results


def fetch_espro_jobs(timeout: float = 15.0) -> list[dict[str, Any]]:
    """Busca vagas públicas de Jovem Aprendiz e Estágio no portal da Espro."""
    results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    with httpx.Client(timeout=timeout, headers=HEADERS, follow_redirects=True) as client:
        for url in ESPRO_URLS:
            try:
                resp = client.get(url)
                if resp.status_code >= 400:
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
            except Exception as exc:
                logger.warning("Erro ao consultar Espro (%s): %s", url, exc)
                continue

            for link in soup.select("a[href]"):
                href = (link.get("href") or "").strip()
                title = " ".join(link.get_text(" ", strip=True).split())
                if not href or not title or len(title) < 6:
                    continue
                lower_title = title.lower()
                if "aprendiz" not in lower_title and "estágio" not in lower_title and "estagio" not in lower_title:
                    continue
                if href.startswith("/"):
                    href = "https://www.espro.org.br" + href
                if not href.startswith("http") or href in seen_urls:
                    continue
                seen_urls.add(href)

                results.append(
                    {
                        "title": title[:180],
                        "company_name": "Espro",
                        "location": "Brasil",
                        "workplace_type": "Presencial",
                        "contract_type": _infer_primeiro_emprego_contract(title, default="Aprendiz"),
                        "category": infer_category(title),
                        "description": f"Oportunidade de {title} divulgada pela Espro para primeiro emprego.",
                        "external_url": href,
                        "source": "espro",
                    }
                )
    return results


def collect_primeiro_emprego_jobs(limit_per_query: int = 20) -> list[dict[str, Any]]:
    """Coleta vagas de Aprendiz e Estágio da Gupy e Espro."""
    jobs = fetch_gupy_jobs(limit_per_query=limit_per_query)
    jobs.extend(fetch_espro_jobs())
    return jobs


def run_primeiro_emprego_scraper(
    db_session_factory,
    backup_session_factory=None,
    limit_per_query: int = 20,
) -> int:
    """Executa a coleta e salva as vagas no banco."""
    jobs = collect_primeiro_emprego_jobs(limit_per_query=limit_per_query)
    if not jobs:
        return 0
    return save_scraped_jobs(jobs, db_session_factory, backup_session_factory=backup_session_factory)
