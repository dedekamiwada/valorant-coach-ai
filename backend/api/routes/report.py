from fastapi import APIRouter, HTTPException, Depends
from config import get_settings, Settings
from services.llm_client import LLMClient
from services.knowledge_base import KnowledgeBase
from services.report_generator import ReportGenerator
from api.routes.analysis import analyses

router = APIRouter(prefix="/report", tags=["report"])


def get_report_generator(settings: Settings = Depends(get_settings)) -> ReportGenerator:
    if not settings.groq_configured:
        raise HTTPException(
            status_code=503,
            detail="GROQ_API_KEY não configurada. Adicione sua chave em backend/.env para gerar relatórios.",
        )

    llm = LLMClient(api_key=settings.groq_api_key, model=settings.groq_model)

    # Knowledge base é opcional — funciona sem Ollama rodando
    kb = None
    try:
        kb = KnowledgeBase(
            persist_path=settings.chroma_persist_path,
            ollama_host=settings.ollama_host,
        )
    except Exception:
        pass

    return ReportGenerator(llm_client=llm, knowledge_base=kb)


@router.get("/{analysis_id}")
async def get_report(
    analysis_id: str,
    generator: ReportGenerator = Depends(get_report_generator),
):
    match = analyses.get(analysis_id)
    if not match:
        raise HTTPException(status_code=404, detail="Análise não encontrada.")
    if match.analysis_status == "processing":
        raise HTTPException(status_code=409, detail="Análise ainda em andamento. Aguarde a conclusão.")
    if match.analysis_status == "failed":
        raise HTTPException(status_code=422, detail="Análise falhou. Tente novamente.")
    if match.analysis_status != "completed":
        raise HTTPException(status_code=409, detail=f"Status da análise: {match.analysis_status}")

    try:
        report = await generator.generate(match)
        return report
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao gerar relatório: {e}")
