"""Pipeline de análise de VODs de pros.

Recebe o vídeo de um pro, roda o mesmo motor de análise por frames (vision +
síntese de ações + motor de veredito) usado para VODs de usuário e, ao fim,
transforma cada ação de alta qualidade em uma entrada textual na base de
conhecimento de pros (coleção ``pro_analyses`` do ChromaDB).

O resultado é *o que o pro fez de correto* — armazenado em texto, igual às
entradas manuais (``POST /pro/add``) e às pré-construídas (``POST /pro/seed``).
"""
from __future__ import annotations

import os
import uuid
from typing import Optional

from config import Settings
from models.action import Action
from models.round import MatchAnalysis, RoundAnalysis
from models.verdict import Verdict, VerdictType
from services.frame_extractor import FrameExtractor
from services.frame_synthesizer import pick_key_actions, synthesize_actions
from services.gameplay_detector import (
    GameplayDetectionFailed,
    GameplayDetector,
    segments_to_round_windows,
)
from services.knowledge_base import KnowledgeBase
from services.llm_client import LLMClient
from services.match_parser import MatchMeta, RoundMeta, get_player_puuid, parse_match
from services.round_timer import RoundWindow, clamp_to_video, estimate_rounds
from services.valorant_api import ValorantAPI
from services.verdict_engine import VerdictEngine
from services.vision_analyzer import VisionAnalyzer
from services.vod_ingestion import VodIngestion


# Só criamos entrada na base se o veredito indica que o pro fez algo
# genuinamente bom com confiança razoável.
STRENGTH_VERDICTS = {VerdictType.SKILL}
STRENGTH_MIN_CONFIDENCE = 0.55


def _estimate_rounds_from_duration(duration_sec: float) -> int:
    """VODs de pros geralmente vêm sem ``match_id``. Estima quantos rounds
    cabem na duração total assumindo ~120s por round (buy + action)."""
    if duration_sec <= 0:
        return 1
    approx = int(round(duration_sec / 120.0))
    return max(1, min(approx, 30))


def _fallback_round_metas(num_rounds: int) -> list[RoundMeta]:
    """Gera ``RoundMeta`` neutros quando não temos dados reais da partida.

    Usamos ``full_buy`` por padrão (cenário mais comum em VODs de VCT) e
    marcamos o round como vencido — pros perdem rounds também, mas como o
    objetivo é extrair *o que funcionou bem*, marcar como vencido evita que
    o motor reclassifique SKILL como LUCKY (ver ``VerdictEngine.evaluate``).
    """
    metas: list[RoundMeta] = []
    for round_num in range(1, num_rounds + 1):
        side = "attack" if round_num <= 12 else "defense"
        economy = "pistol" if round_num in (1, 13) else "full_buy"
        metas.append(
            RoundMeta(
                round_num=round_num,
                side=side,
                economy_type=economy,
                round_won=True,
                win_condition="Elimination",
                loadout_value=4000,
                remaining_credits=0,
                spent_credits=4000,
                weapon_name="vandal",
                armor_name="heavy",
                kills=0,
                deaths=0,
                assists=0,
                damage_dealt=0,
            )
        )
    return metas


def _find_vod(vod_id: str, upload_dir: str) -> Optional[str]:
    for ext in (".mp4", ".mkv", ".mov", ".avi", ".webm"):
        candidate = os.path.join(upload_dir, f"{vod_id}{ext}")
        if os.path.exists(candidate):
            return candidate
    return None


def _parse_timestamp(s: str) -> float:
    """Aceita ``M:SS``, ``H:MM:SS`` ou segundos puros. Levanta ``ValueError`` em formatos
    inválidos — o caller deve capturar e devolver 400 pro usuário."""
    s = s.strip()
    if not s:
        raise ValueError("timestamp vazio")
    parts = s.split(":")
    try:
        nums = [float(p) for p in parts]
    except ValueError as exc:
        raise ValueError(f"timestamp inválido: {s!r}") from exc
    if len(nums) == 1:
        return nums[0]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    raise ValueError(f"timestamp inválido: {s!r}")


def parse_gameplay_segments(raw: str) -> list[tuple[float, float]]:
    """Converte ``"2:15-28:40, 31:00-55:20"`` → ``[(135.0, 1720.0), (1860.0, 3320.0)]``.

    Formato aceito: ranges separados por vírgula, cada range em
    ``<start>-<end>`` onde ``<start>`` e ``<end>`` seguem ``_parse_timestamp``.
    String vazia retorna lista vazia.
    """
    raw = (raw or "").strip()
    if not raw:
        return []
    segments: list[tuple[float, float]] = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" not in chunk:
            raise ValueError(
                f"trecho inválido {chunk!r}: use o formato <start>-<end>"
            )
        start_s, end_s = chunk.split("-", 1)
        start = _parse_timestamp(start_s)
        end = _parse_timestamp(end_s)
        if end <= start:
            raise ValueError(
                f"trecho inválido {chunk!r}: fim ({end}s) deve ser > início ({start}s)"
            )
        segments.append((start, end))
    return segments


def _build_round_metas_for(count: int) -> list[RoundMeta]:
    """Alias para ``_fallback_round_metas`` com nome mais expressivo — usado
    quando a detecção visual retornou ``count`` rounds e precisamos de um
    ``RoundMeta`` neutro por round (sem dados da Henrik API)."""
    return _fallback_round_metas(count)


async def _fetch_match_meta(
    valorant_api: ValorantAPI,
    player_name: str,
    player_tag: str,
    match_id: Optional[str],
    settings: Settings,
) -> tuple[Optional[MatchMeta], list[RoundMeta]]:
    if not match_id or not settings.henrik_api_key:
        return None, []
    try:
        api_response = await valorant_api.get_match(match_id)
        puuid = get_player_puuid(api_response, player_name, player_tag)
        if not puuid:
            return None, []
        meta = parse_match(api_response, puuid)
        return meta, meta.rounds
    except Exception:
        return None, []


async def _analyze_frames(
    frame_paths: list[str],
    vision: VisionAnalyzer,
    agent: str,
    round_num: int,
    side: str,
    economy_type: str,
) -> list:
    ctx = {
        "agent": agent,
        "round_num": round_num,
        "side": side,
        "economy_type": economy_type,
    }
    results = []
    for path in frame_paths:
        try:
            fa = await vision.analyze_frame(path, ctx)
            results.append(fa)
        except Exception:
            continue
    return results


async def analyze_pro_vod(
    analysis_id: str,
    vod_id: str,
    pro_name: str,
    agent: str,
    map_name: str,
    player_name: str,
    player_tag: str,
    match_id: Optional[str],
    services: dict,
    broadcast,
    match_store: dict,
    kb: KnowledgeBase,
    gameplay_segments: Optional[list[tuple[float, float]]] = None,
) -> dict:
    """Orquestra o pipeline de análise de VOD de pro.

    ``broadcast`` deve ter a mesma assinatura de
    ``ConnectionManager.broadcast_progress``. ``match_store`` é o dicionário
    compartilhado com ``api.routes.analysis.analyses`` — assim o progresso
    fica visível na mesma página de acompanhamento (``/analysis/<id>``).
    """
    settings: Settings = services["settings"]
    ingestion: VodIngestion = services["ingestion"]
    extractor: FrameExtractor = services["extractor"]
    vision: VisionAnalyzer = services["vision"]
    llm: LLMClient = services["llm"]
    valorant_api: ValorantAPI = services["valorant_api"]
    verdict_engine = VerdictEngine(llm, settings.confidence_threshold_rules)

    match = match_store[analysis_id]
    match.analysis_status = "processing"

    try:
        # 1. Localiza o VOD
        await broadcast(analysis_id, "ingestion", 0.03, "Localizando VOD do pro...")
        vod_path = _find_vod(vod_id, settings.upload_dir)
        if not vod_path:
            raise FileNotFoundError(
                f"VOD {vod_id} não encontrado em {settings.upload_dir}"
            )

        video_duration = extractor.get_video_duration(vod_path)
        await broadcast(
            analysis_id,
            "ingestion",
            0.06,
            f"VOD do pro carregado — {video_duration / 60:.1f} min",
        )

        # 2. Metadados da partida (Henrik API) ou fallback
        await broadcast(
            analysis_id,
            "api_fetch",
            0.10,
            "Buscando dados da partida..." if match_id else "Sem match_id — usando rounds estimados.",
        )
        meta, round_metas = await _fetch_match_meta(
            valorant_api, player_name, player_tag, match_id, settings
        )

        if meta is not None:
            match.map_name = meta.map_name or map_name
        else:
            match.map_name = map_name

        # 3. Janelas de tempo dos rounds — se temos dados reais da Henrik API,
        #    ainda usamos ``estimate_rounds`` com o ``num_rounds`` exato. Caso
        #    contrário, tentamos detecção visual (boa pra VODs de YouTube com
        #    intro, ads e talking head no meio) antes de cair no estimador
        #    uniforme como fallback final.
        windows: list[RoundWindow] = []
        detection_used: str = "estimate_rounds"

        if round_metas:
            num_rounds = len(round_metas)
            await broadcast(
                analysis_id,
                "api_fetch",
                0.15,
                f"Mapa: {match.map_name} | {num_rounds} rounds (Henrik API)",
            )
            await broadcast(
                analysis_id, "timing", 0.18, "Calculando timestamps dos rounds..."
            )
            windows = clamp_to_video(
                estimate_rounds(video_duration, num_rounds), video_duration
            )

        elif gameplay_segments:
            # Usuário passou trechos manuais de gameplay (ex: "2:15-28:40"). Cada
            # trecho é dividido em rounds via estimate_rounds dentro do recorte.
            await broadcast(
                analysis_id,
                "timing",
                0.18,
                f"Usando {len(gameplay_segments)} trecho(s) de gameplay informado(s) manualmente...",
            )
            for seg_start, seg_end in gameplay_segments:
                seg_duration = seg_end - seg_start
                seg_rounds = _estimate_rounds_from_duration(seg_duration)
                seg_windows = estimate_rounds(seg_duration, seg_rounds)
                # Desloca as janelas do segmento para o tempo real no vídeo.
                for w in seg_windows:
                    windows.append(
                        RoundWindow(
                            round_num=len(windows) + 1,
                            start_sec=round(w.start_sec + seg_start, 1),
                            end_sec=round(min(w.end_sec + seg_start, seg_end), 1),
                            analysis_start=round(
                                min(w.analysis_start + seg_start, seg_end - 5), 1
                            ),
                            buy_phase_sec=w.buy_phase_sec,
                            is_pistol=w.is_pistol,
                            is_overtime=w.is_overtime,
                        )
                    )
            num_rounds = len(windows)
            round_metas = _build_round_metas_for(num_rounds)
            detection_used = "manual_segments"

        else:
            # Detecção visual — 1 frame a cada 5s, classificado pela llava em
            # action/buy/round_end/non_gameplay. Funciona pra VOD de YouTube com
            # intro e ads no meio. Fallback pro estimate_rounds se falhar.
            await broadcast(
                analysis_id,
                "timing",
                0.15,
                "Detectando trechos de gameplay no vídeo (isso pode levar alguns minutos)...",
            )
            sample_dir = os.path.join(settings.upload_dir, vod_id, "_gameplay_samples")
            try:
                detector = GameplayDetector(
                    host=settings.ollama_host,
                    model=settings.ollama_vision_model,
                    sampling_interval_sec=5,
                )
                segments = detector.detect(
                    vod_path, sample_dir, video_duration_sec=video_duration
                )
                windows = segments_to_round_windows(segments)
                detection_used = "visual_detection"
                num_rounds = len(windows)
                round_metas = _build_round_metas_for(num_rounds)
                total_gameplay_sec = sum(
                    seg.end_sec - seg.start_sec for seg in segments
                )
                await broadcast(
                    analysis_id,
                    "timing",
                    0.18,
                    f"{num_rounds} round(s) detectado(s) em "
                    f"{total_gameplay_sec / 60:.1f} min de gameplay "
                    f"({len(segments)} segmento(s) separado(s) por ad/intro).",
                )
            except GameplayDetectionFailed as exc:
                await broadcast(
                    analysis_id,
                    "timing",
                    0.17,
                    f"Detecção visual falhou ({exc}) — usando estimativa por duração.",
                )
                num_rounds = _estimate_rounds_from_duration(video_duration)
                round_metas = _build_round_metas_for(num_rounds)
                windows = clamp_to_video(
                    estimate_rounds(video_duration, num_rounds), video_duration
                )
                detection_used = "estimate_rounds"

        if not windows:
            # Não conseguimos derivar nenhum round (segmentos vazios ou
            # estimativa zerou). Sem rounds não há nada a analisar.
            raise ValueError(
                "Nenhum round identificado no VOD. Tente usar o campo "
                "'Trechos de gameplay' informando o intervalo manualmente."
            )

        await broadcast(
            analysis_id,
            "timing",
            0.19,
            f"Fonte dos rounds: {detection_used}. Iniciando análise detalhada de {len(windows)} round(s)...",
        )

        # 4. Frame analysis + síntese + veredito por round
        for idx, window in enumerate(windows):
            round_num = window.round_num
            round_meta = round_metas[idx] if idx < len(round_metas) else round_metas[-1]

            progress = 0.20 + (idx / max(1, num_rounds)) * 0.70
            await broadcast(
                analysis_id,
                "frame_analysis",
                progress,
                f"Round {round_num}/{num_rounds} — {round_meta.side.upper()} | "
                f"{round_meta.economy_type.replace('_', ' ').upper()}",
                {"current_round": round_num, "total_rounds": num_rounds},
            )

            round_analysis = RoundAnalysis(
                round_num=round_num,
                side=round_meta.side,
                economy_type=round_meta.economy_type,
                round_won=round_meta.round_won,
            )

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

            frame_analyses = await _analyze_frames(
                frame_paths,
                vision,
                agent,
                round_num,
                round_meta.side,
                round_meta.economy_type,
            )

            actions = synthesize_actions(
                frames=frame_analyses,
                round_num=round_num,
                side=round_meta.side,
                economy=round_meta.economy_type,
                loadout_value=round_meta.loadout_value,
                agent=agent,
                weapon=round_meta.weapon_name,
                frame_interval_sec=settings.frame_interval_seconds,
                analysis_start_sec=window.analysis_start,
            )
            key_actions = pick_key_actions(actions, max_actions=5)

            # Só guardamos (action, verdict) quando a avaliação funciona, para
            # que ``round_analysis.actions`` e ``round_analysis.verdicts`` fiquem
            # posicionalmente alinhados — ``extract_pro_strengths_from_match``
            # depende desse alinhamento no ``zip`` abaixo.
            for action in key_actions:
                try:
                    verdict = await verdict_engine.evaluate(
                        action.model_dump(), round_meta.round_won
                    )
                except Exception:
                    continue
                round_analysis.actions.append(action)
                round_analysis.verdicts.append(verdict)

            match.rounds.append(round_analysis)

        # 5. Extrai pontos fortes e persiste na KB
        await broadcast(
            analysis_id,
            "extract_strengths",
            0.92,
            "Extraindo pontos fortes do pro...",
        )
        entries = extract_pro_strengths_from_match(
            match=match, pro_name=pro_name, map_name=match.map_name
        )

        added, errors = 0, []
        for entry in entries:
            try:
                kb.add_pro_analysis(entry)
                added += 1
            except Exception as exc:
                errors.append(str(exc))

        match.analysis_status = "completed"
        await broadcast(
            analysis_id,
            "completed",
            1.0,
            (
                f"Análise concluída! {added} ponto(s) forte(s) do pro "
                f"{pro_name} adicionado(s) à base de conhecimento."
            ),
            {
                "analysis_id": analysis_id,
                "rounds_analyzed": len(match.rounds),
                "strengths_added": added,
                "errors": errors,
                "is_pro_vod": True,
            },
        )
        return {"added": added, "errors": errors, "rounds": len(match.rounds)}

    except Exception as exc:
        match.analysis_status = "failed"
        await broadcast(analysis_id, "error", 0.0, f"Erro: {exc}")
        raise


# ──────────────────────────────────────────────────────────────────────────────
# Extração textual — a parte nova: transformar ação + veredito em entrada
# ``pro_analysis`` armazenada no ChromaDB.
# ──────────────────────────────────────────────────────────────────────────────


def _describe_action(action: Action) -> str:
    action_type = (action.action_type or "").replace("_", " ").strip() or "ação"
    detail = action.action_detail or ""
    if detail:
        return f"{action_type} — {detail}"
    return action_type


def _describe_situation(action: Action, round_analysis: RoundAnalysis) -> str:
    side_pt = "atacando" if action.side == "attack" else "defendendo"
    economy_pt = action.economy.replace("_", " ") if action.economy else "economia desconhecida"
    hp_note = ""
    if action.hp_at_moment is not None:
        hp_note = f", com {action.hp_at_moment}HP"
    fa = action.frame_analysis
    enemies_note = ""
    if fa and fa.enemies_visible:
        enemies_note = f", {fa.enemies_visible} inimigo(s) visível(is)"
    position_note = ""
    if fa and fa.player_position:
        position_note = f" em {fa.player_position}"
    return (
        f"Round {round_analysis.round_num} {side_pt} ({economy_pt})"
        f"{position_note}{hp_note}{enemies_note}"
    )


def _describe_outcome(action: Action, verdict: Verdict) -> str:
    return verdict.reasoning or "Execução consistente com o padrão de um pro."


def _lesson_from_verdict(verdict: Verdict) -> str:
    if verdict.lesson:
        return verdict.lesson
    # Fallback: lição genérica derivada do raciocínio.
    return (
        "Replique essa decisão em contextos similares: leitura + execução "
        "sem hesitar."
    )


def extract_pro_strengths_from_match(
    match: MatchAnalysis,
    pro_name: str,
    map_name: str,
) -> list[dict]:
    """Percorre ``match.rounds`` e gera entradas de ``ProAnalysis`` (um dict
    por ação cujo veredito é ``SKILL`` com confiança suficiente).

    O resultado já está no formato consumido por
    ``KnowledgeBase.add_pro_analysis`` e ``POST /pro/add``.
    """
    entries: list[dict] = []

    for round_analysis in match.rounds:
        # Zipa ações e verdicts posicionalmente (é assim que o pipeline salva).
        for action, verdict in zip(round_analysis.actions, round_analysis.verdicts):
            if verdict.verdict not in STRENGTH_VERDICTS:
                continue
            if verdict.confidence < STRENGTH_MIN_CONFIDENCE:
                continue

            entries.append(
                {
                    "id": str(uuid.uuid4()),
                    "pro": pro_name,
                    "agent": match.agent,
                    "map": map_name or match.map_name or "unknown",
                    "side": action.side,
                    "economy": action.economy,
                    "situation": _describe_situation(action, round_analysis),
                    "action": _describe_action(action),
                    "outcome": _describe_outcome(action, verdict),
                    "verdict": verdict.verdict.value
                    if hasattr(verdict.verdict, "value")
                    else str(verdict.verdict),
                    "reasoning": verdict.reasoning
                    or f"{pro_name} executou com timing e leitura de pro.",
                    "lesson": _lesson_from_verdict(verdict),
                }
            )

    return entries
