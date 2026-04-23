"""
Rotas para gerenciar a knowledge base de análises de pros.
GET  /pro/analyses        — lista todas as análises
GET  /pro/count           — total de entradas
POST /pro/add             — adiciona uma análise manualmente
POST /pro/seed            — carrega as 50 análises pré-construídas
DELETE /pro/clear         — limpa toda a knowledge base
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional

from config import get_settings, Settings
from services.knowledge_base import KnowledgeBase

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
