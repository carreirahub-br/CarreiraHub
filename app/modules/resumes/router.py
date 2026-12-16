from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.core.assistant import (
    AssistantError,
    ChatRequest,
    ask_assistant,
    has_context,
    limiter,
    origin_allowed,
)
from app.core.config import get_settings
from app.core.local_analyzer import analyze_locally
from app.core.pdf_parser import PdfParseError, parse_resume_pdf
from app.core.templating import templates

router = APIRouter()
MAX_PDF_BYTES = 5 * 1024 * 1024


@router.get("/curriculo", include_in_schema=False)
def resume_builder(request: Request):
    return templates.TemplateResponse(
        request,
        "pages/resume_builder.html",
        {
            "assistant_enabled": True,
            "meta_title": "Criar currículo grátis | CarreiraHub",
            "meta_description": (
                "Monte um currículo profissional gratuito, com pré-visualização em tempo real "
                "e exportação em PDF. Seus dados ficam apenas no seu navegador."
            ),
            "canonical_path": "/curriculo",
        },
    )


@router.post("/api/chat", include_in_schema=False)
async def chat(body: ChatRequest, request: Request) -> dict[str, object]:
    settings = get_settings()
    host = request.headers.get("host", "")
    if not origin_allowed(request.headers.get("origin"), host):
        raise HTTPException(status_code=403, detail="Origem não permitida.")
    if not has_context(body):
        raise HTTPException(
            status_code=422,
            detail=(
                "Cole a descrição da vaga ou preencha cargo, resumo, experiência ou habilidades."
            ),
        )
    if not settings.assistant_enabled:
        return analyze_locally(body)
    client_host = request.client.host if request.client else "local"
    if not limiter.allow(
        client_host,
        settings.assistant_rate_limit,
        settings.assistant_rate_window,
    ):
        raise HTTPException(
            status_code=429,
            detail="Limite temporário de mensagens atingido. Tente novamente em alguns minutos.",
        )
    try:
        return await ask_assistant(body, settings)
    except AssistantError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/api/parse-pdf", include_in_schema=False)
async def parse_pdf(request: Request, file: UploadFile = File(...)) -> dict[str, object]:
    host = request.headers.get("host", "")
    if not origin_allowed(request.headers.get("origin"), host):
        raise HTTPException(status_code=403, detail="Origem não permitida.")

    filename = (file.filename or "").lower()
    content_type = (file.content_type or "").lower()
    if not filename.endswith(".pdf") and content_type != "application/pdf":
        raise HTTPException(status_code=422, detail="Envie um arquivo no formato PDF.")

    data = await file.read()
    if not data:
        raise HTTPException(status_code=422, detail="O arquivo PDF está vazio.")
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="O arquivo PDF deve ter no máximo 5 MB.")

    try:
        return parse_resume_pdf(data)
    except PdfParseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
