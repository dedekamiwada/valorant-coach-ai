"""
Rotas para gerenciar a knowledge base de análises de pros.
GET  /pro/analyses        — lista todas as análises
GET  /pro/count           — total de entradas
POST /pro/add             — adiciona uma análise manualmente
POST /pro/seed            — carrega as 50 análises pré-construídas
POST /pro/analyze-vod     — recebe o VOD de um pro, roda a IA e armazena
                            em texto o que ele faz de correto
DELETE /pro/clear         — limpa toda a knowledge base
"""
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional

from api.routes.analysis import analyses as analyses_store
from api.routes.analysis import get_services
from api.websocket import manager
from config import Settings, get_settings
from models.round import MatchAnalysis
from services.knowledge_base import KnowledgeBase
from services.pro_vod_analyzer import analyze_pro_vod, parse_gameplay_segments

router = APIRouter(prefix="/pro", tags=["pro"])


def get_kb(settings: Settings = Depends(get_settings)) -> KnowledgeBase:
    try:
        return KnowledgeBase(
            persist_path=settings.chroma_persist_path,
            ollama_host=settings.ollama_host,
        )
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Knowledge base indisponível: {e}")


class ProAnalysisInput(BaseModel):
    id: Optional[str] = None
    pro: str
    agent: str
    map: str
    side: str                    # "attack" | "defense"
    economy: str                 # "eco" | "force_buy" | "half_buy" | "full_buy"
    situation: str
    action: str
    outcome: str
    verdict: str                 # "SKILL" | "LUCKY" | "MISTAKE" | "NEUTRAL"
    reasoning: str
    lesson: Optional[str] = None


@router.get("/count")
async def get_count(kb: KnowledgeBase = Depends(get_kb)):
    return {"count": kb.count()}


@router.get("/analyses")
async def list_analyses(
    agent: Optional[str] = None,
    verdict: Optional[str] = None,
    limit: int = 50,
    kb: KnowledgeBase = Depends(get_kb),
):
    try:
        where = {}
        if agent:
            where["agent"] = agent
        if verdict:
            where["verdict"] = verdict

        result = kb.collection.get(
            where=where if where else None,
            limit=limit,
            include=["documents", "metadatas"],
        )
        items = [
            {"id": result["ids"][i], "document": result["documents"][i], **result["metadatas"][i]}
            for i in range(len(result["ids"]))
        ]
        return {"total": len(items), "items": items}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/add")
async def add_analysis(
    body: ProAnalysisInput,
    kb: KnowledgeBase = Depends(get_kb),
):
    import uuid
    analysis = body.model_dump()
    if not analysis.get("id"):
        analysis["id"] = str(uuid.uuid4())

    try:
        kb.add_pro_analysis(analysis)
        return {"success": True, "id": analysis["id"], "total": kb.count()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao adicionar análise: {e}")


@router.post("/seed")
async def seed_database(
    clear_first: bool = False,
    kb: KnowledgeBase = Depends(get_kb),
):
    from data.pro_analyses import PRO_ANALYSES

    if clear_first:
        try:
            kb.chroma.delete_collection("pro_analyses")
            import chromadb
            kb.collection = kb.chroma.get_or_create_collection(
                name="pro_analyses",
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Erro ao limpar: {e}")

    added, skipped, errors = 0, 0, []
    for analysis in PRO_ANALYSES:
        try:
            existing = kb.chroma.get_collection("pro_analyses").get(ids=[analysis["id"]])
            if existing["ids"]:
                skipped += 1
                continue
            kb.add_pro_analysis(analysis)
            added += 1
        except Exception as e:
            errors.append({"id": analysis["id"], "error": str(e)})

    return {
        "success": len(errors) == 0,
        "added": added,
        "skipped": skipped,
        "errors": errors,
        "total": kb.count(),
    }


@router.delete("/clear")
async def clear_database(kb: KnowledgeBase = Depends(get_kb)):
    try:
        count_before = kb.count()
        kb.chroma.delete_collection("pro_analyses")
        kb.collection = kb.chroma.get_or_create_collection(
            name="pro_analyses",
            metadata={"hnsw:space": "cosine"},
        )
        return {"success": True, "deleted": count_before, "total": 0}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ──────────────────────────────────────────────────────────────────────────────
# Análise de VOD de pro via IA
# ──────────────────────────────────────────────────────────────────────────────


class AnalyzeProVodRequest(BaseModel):
    vod_id: str
    pro: str
    agent: str
    map: str
    player_name: Optional[str] = ""
    player_tag: Optional[str] = ""
    region: Optional[str] = "na"
    match_id: Optional[str] = None
    # Trechos de gameplay informados manualmente pelo usuário (ex.: pular ads
    # de mentoria no meio do VOD do YouTube). Formato:
    # ``"2:15-28:40, 31:00-55:20"``. Se ausente/vazio, o backend roda detecção
    # visual automática (mais lento) ou cai na estimativa por duração.
    gameplay_ranges: Optional[str] = ""


@router.post("/analyze-vod")
async def analyze_pro_vod_endpoint(
    body: AnalyzeProVodRequest,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_settings),
    services: dict = Depends(get_services),
):
    """Recebe o VOD de um pro, roda o pipeline de análise com IA e grava em
    texto, na base de conhecimento (``pro_analyses``), o que o pro fez de
    correto. O progresso é transmitido pelo WebSocket ``/ws/{analysis_id}``.
    """
    try:
        kb = KnowledgeBase(
            persist_path=settings.chroma_persist_path,
            ollama_host=settings.ollama_host,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Knowledge base indisponível: {exc}"
        )

    # Valida os trechos manuais antes de aceitar o job — erros aqui viram
    # HTTP 400 com mensagem acionável, em vez de explodir no background task.
    try:
        parsed_ranges = parse_gameplay_segments(body.gameplay_ranges or "")
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Trechos de gameplay inválidos: {exc}",
        )

    analysis_id = str(uuid.uuid4())
    player_label = (
        f"{body.player_name}#{body.player_tag}"
        if body.player_name
        else body.pro or "Pro"
    )

    analyses_store[analysis_id] = MatchAnalysis(
        match_id=analysis_id,
        player_name=player_label,
        agent=body.agent,
        map_name=body.map or "unknown",
        analysis_status="pending",
    )

    background_tasks.add_task(
        analyze_pro_vod,
        analysis_id=analysis_id,
        vod_id=body.vod_id,
        pro_name=body.pro,
        agent=body.agent,
        map_name=body.map,
        player_name=body.player_name or "",
        player_tag=body.player_tag or "",
        match_id=body.match_id,
        services=services,
        broadcast=manager.broadcast_progress,
        match_store=analyses_store,
        kb=kb,
        gameplay_segments=parsed_ranges or None,
    )

    return {
        "analysis_id": analysis_id,
        "status": "started",
        "message": (
            "Análise do VOD do pro iniciada. Acompanhe o progresso via "
            "WebSocket /ws/{analysis_id} ou GET /analysis/{analysis_id}."
        ),
    }
