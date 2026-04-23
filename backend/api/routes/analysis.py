import os
import uuid
import asyncio
from typing import Dict
from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel

from config import get_settings, Settings
from services.vod_ingestion import VodIngestion
from services.frame_extractor import FrameExtractor
from services.vision_analyzer import VisionAnalyzer
from services.llm_client import LLMClient
from services.verdict_engine import VerdictEngine
from services.valorant_api import ValorantAPI
from services.match_parser import parse_match, get_player_puuid, MatchMeta, RoundMeta
from services.round_timer import estimate_rounds, clamp_to_video
from services.frame_synthesizer import synthesize_actions, pick_key_actions
from models.round import MatchAnalysis, RoundAnalysis
from api.websocket import manager

router = APIRouter(prefix="/analysis", tags=["analysis"])

# In-memory store (substituir por banco em produção)
analyses: Dict[str, MatchAnalysis] = {}


class StartAnalysisRequest(BaseModel):
    vod_id: str
    agent: str
    player_name: str = ""
    player_tag: str = ""
    region: str = "na"
    match_id: str | None = None


def get_services(settings: Settings = Depends(get_settings)):
    return {
        "ingestion": VodIngestion(upload_dir=settings.upload_dir),
        "extractor": FrameExtractor(
            interval_seconds=settings.frame_interval_seconds,
            max_frames_per_round=settings.max_frames_per_round,
        ),
        "vision": VisionAnalyzer(host=settings.ollama_host, model=settings.ollama_vision_model),
        "llm": LLMClient(api_key=settings.groq_api_key, model=settings.groq_model),
        "valorant_api": ValorantAPI(
            api_key=settings.henrik_api_key,
            base_url=settings.henrik_api_base,
        ),
        "settings": settings,
    }


@router.post("/start")
async def start_analysis(
    body: StartAnalysisRequest,
    background_tasks: BackgroundTasks,
    services: dict = Depends(get_services),
):
    analysis_id = str(uuid.uuid4())
    player_label = f"{body.player_name}#{body.player_tag}" if body.player_name else "Anônimo"
    match = MatchAnalysis(
        match_id=analysis_id,
        player_name=player_label,
        agent=body.agent,
        map_name="unknown",
        analysis_status="pending",
    )
    analyses[analysis_id] = match

    background_tasks.add_task(
        run_analysis_pipeline,
        analysis_id=analysis_id,
        vod_id=body.vod_id,
        body=body,
        services=services,
    )

    return {
        "analysis_id": analysis_id,
        "status": "started",
        "message": "Análise iniciada. Conecte no WebSocket /ws/{analysis_id} para acompanhar o progresso.",
    }


@router.get("/{analysis_id}")
async def get_analysis(analysis_id: str):
    match = analyses.get(analysis_id)
    if not match:
        raise HTTPException(status_code=404, detail="Análise não encontrada.")
    return match


# ── Pipeline ──────────────────────────────────────────────────────────────────

async def run_analysis_pipeline(
    analysis_id: str,
    vod_id: str,
    body: StartAnalysisRequest,
    services: dict,
):
    match = analyses[analysis_id]
    match.analysis_status = "processing"

    settings: Settings = services["settings"]
    ingestion: VodIngestion = services["ingestion"]
    extractor: FrameExtractor = services["extractor"]
    vision: VisionAnalyzer = services["vision"]
    llm: LLMClient = services["llm"]
    valorant_api: ValorantAPI = services["valorant_api"]
    verdict_engine = VerdictEngine(llm, settings.confidence_threshold_rules)

    try:
        # ── 1. Localiza o VOD ─────────────────────────────────────────────────
        await manager.broadcast_progress(analysis_id, "ingestion", 0.03, "Localizando VOD...")
        vod_path = _find_vod(vod_id, settings.upload_dir)
        if not vod_path:
            raise FileNotFoundError(f"VOD {vod_id} não encontrado em {settings.upload_dir}")

        video_duration = extractor.get_video_duration(vod_path)
        await manager.broadcast_progress(
            analysis_id, "ingestion", 0.06,
            f"VOD carregado — {video_duration / 60:.1f} min",
        )

        # ── 2. Dados da API Valorant ──────────────────────────────────────────
        await manager.broadcast_progress(analysis_id, "api_fetch", 0.10, "Buscando dados da partida...")
        match_meta, round_metas = await _fetch_match_meta(
            body, valorant_api, settings, match
        )

        num_rounds = len(round_metas)
        await manager.broadcast_progress(
            analysis_id, "api_fetch", 0.15,
            f"Mapa: {match.map_name} | {num_rounds} rounds encontrados",
        )

        # ── 3. Estima timestamps dos rounds ───────────────────────────────────
        await manager.broadcast_progress(analysis_id, "timing", 0.18, "Calculando timestamps dos rounds...")
        windows = estimate_rounds(video_duration, num_rounds)
        windows = clamp_to_video(windows, video_duration)

        # ── 4. Loop de análise por round ──────────────────────────────────────
        for idx, window in enumerate(windows):
            round_num = window.round_num
            round_meta = round_metas[idx] if idx < len(round_metas) else _fallback_round(round_num)

            progress = 0.20 + (idx / num_rounds) * 0.70
            await manager.broadcast_progress(
                analysis_id, "frame_analysis", progress,
                f"Round {round_num}/{num_rounds} — {round_meta.side.upper()} | {round_meta.economy_type.replace('_', ' ').upper()}",
                {"current_round": round_num, "total_rounds": num_rounds},
            )

            round_analysis = RoundAnalysis(
                round_num=round_num,
                side=round_meta.side,
                economy_type=round_meta.economy_type,
                round_won=round_meta.round_won,
            )

            # 4a. Extrai frames do segmento do round
            frames_dir = ingestion.get_frames_dir(vod_id, round_num)
            frame_paths = extractor.extract_frames(
                vod_path,
                frames_dir,
                round_start=window.analysis_start,
                round_end=window.end_sec,
            )

            if not frame_paths:
                match.rounds.append(round_analysis)
                continue

            # 4b. Analisa frames com Ollama vision
            frame_analyses = await _analyze_frames(
                frame_paths, vision, body.agent, round_num,
                round_meta.side, round_meta.economy_type,
            )

            # 4c. Sintetiza frames → Actions
            actions = synthesize_actions(
                frames=frame_analyses,
                round_num=round_num,
                side=round_meta.side,
                economy=round_meta.economy_type,
                loadout_value=round_meta.loadout_value,
                agent=body.agent,
                weapon=round_meta.weapon_name,
                frame_interval_sec=settings.frame_interval_seconds,
                analysis_start_sec=window.analysis_start,
            )
            key_actions = pick_key_actions(actions, max_actions=5)
            round_analysis.actions = key_actions

            # 4d. Veredito para cada action relevante
            for action in key_actions:
                try:
                    verdict = await verdict_engine.evaluate(
                        action.model_dump(), round_meta.round_won
                    )
                    round_analysis.verdicts.append(verdict)
                except Exception as e:
                    continue

            match.rounds.append(round_analysis)

        # ── 5. Concluído ──────────────────────────────────────────────────────
        match.analysis_status = "completed"
        await manager.broadcast_progress(
            analysis_id, "completed", 1.0,
            "Análise concluída! Acesse /report/{analysis_id} para ver o relatório.",
            {"analysis_id": analysis_id, "rounds_analyzed": len(match.rounds)},
        )

    except Exception as e:
        match.analysis_status = "failed"
        await manager.broadcast_progress(analysis_id, "error", 0.0, f"Erro: {e}")


# ── Helpers ────────────────────────────────────────────────────────────────────

def _find_vod(vod_id: str, upload_dir: str) -> str | None:
    for ext in (".mp4", ".mkv", ".mov", ".avi", ".webm"):
        candidate = os.path.join(upload_dir, f"{vod_id}{ext}")
        if os.path.exists(candidate):
            return candidate
    return None


async def _fetch_match_meta(
    body: StartAnalysisRequest,
    valorant_api: ValorantAPI,
    settings: Settings,
    match: MatchAnalysis,
) -> tuple[MatchMeta | None, list[RoundMeta]]:
    """Busca metadados da partida na Henrik API. Retorna fallback se falhar."""
    from services.match_parser import RoundMeta as RM

    if not body.match_id or not settings.henrik_api_key:
        return None, []

    try:
        api_response = await valorant_api.get_match(body.match_id)
        puuid = get_player_puuid(api_response, body.player_name, body.player_tag)
        if not puuid:
            return None, []

        meta = parse_match(api_response, puuid)
        match.map_name = meta.map_name
        return meta, meta.rounds
    except Exception:
        return None, []


def _fallback_round(round_num: int) -> RoundMeta:
    from services.match_parser import RoundMeta
    return RoundMeta(
        round_num=round_num,
        side="attack" if round_num <= 12 else "defense",
        economy_type="pistol" if round_num in (1, 13) else "full_buy",
        round_won=False,
        win_condition="Elimination",
        loadout_value=0,
        remaining_credits=0,
        spent_credits=0,
        weapon_name="unknown",
        armor_name="none",
        kills=0, deaths=0, assists=0, damage_dealt=0,
    )


async def _analyze_frames(
    frame_paths: list[str],
    vision: VisionAnalyzer,
    agent: str,
    round_num: int,
    side: str,
    economy_type: str,
) -> list:
    ctx = {"agent": agent, "round_num": round_num, "side": side, "economy_type": economy_type}
    results = []
    for path in frame_paths:
        try:
            fa = await vision.analyze_frame(path, ctx)
            results.append(fa)
        except Exception:
            continue
    return results
