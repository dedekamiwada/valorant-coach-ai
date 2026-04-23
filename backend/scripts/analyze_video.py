"""
CLI para analisar um VOD real end-to-end sem precisar do frontend.

Uso:
    py scripts/analyze_video.py --video caminho/para/vod.mp4 --agent Jett

    # Com match ID da Henrik API:
    py scripts/analyze_video.py --video vod.mp4 --agent Jett --match-id <uuid>

    # Sem Groq (mock LLM):
    py scripts/analyze_video.py --video vod.mp4 --agent Jett --mock-llm

    # Limita a N rounds (para teste rápido):
    py scripts/analyze_video.py --video vod.mp4 --agent Jett --max-rounds 3
"""
import sys
import os
import asyncio
import argparse
import json
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


RESET = "\033[0m"
BOLD  = "\033[1m"
RED   = "\033[91m"
GRN   = "\033[92m"
YEL   = "\033[93m"
BLU   = "\033[34m"
GRY   = "\033[37m"

VERDICT_COLOR = {"SKILL": GRN, "LUCKY": YEL, "MISTAKE": RED, "NEUTRAL": GRY}


def c(text, color): return f"{color}{text}{RESET}"
def header(title): print(f"\n{BOLD}{'='*60}{RESET}\n  {title}\n{BOLD}{'='*60}{RESET}")


async def run(args):
    from config import get_settings
    from dotenv import load_dotenv
    load_dotenv()
    settings = get_settings()

    header("Valorant VOD Analyzer — Pipeline Completo")
    print(f"  Video : {args.video}")
    print(f"  Agente: {args.agent}")
    print(f"  LLM   : {'[MOCK]' if args.mock_llm else 'Groq ' + settings.groq_model}")
    print(f"  Ollama: {settings.ollama_host}")

    # ── Validar vídeo ─────────────────────────────────────────────────────────
    if not os.path.exists(args.video):
        print(c(f"\nERRO: Arquivo nao encontrado: {args.video}", RED))
        sys.exit(1)

    from services.frame_extractor import FrameExtractor
    extractor = FrameExtractor(
        interval_seconds=settings.frame_interval_seconds,
        max_frames_per_round=settings.max_frames_per_round,
    )

    print(f"\n  Validando video...")
    valid = extractor.validate_video(args.video, settings.min_video_resolution)
    if not valid:
        print(c(f"  AVISO: Resolucao abaixo de {settings.min_video_resolution}p. Continuando mesmo assim.", YEL))

    video_duration = extractor.get_video_duration(args.video)
    print(f"  Duracao: {video_duration/60:.1f} min ({video_duration:.0f}s)")

    # ── API Valorant (opcional) ────────────────────────────────────────────────
    round_metas = []
    map_name = "Desconhecido"

    if args.match_id and settings.henrik_api_key:
        print(f"\n  Buscando dados da Henrik API...")
        try:
            from services.valorant_api import ValorantAPI
            from services.match_parser import parse_match, get_player_puuid
            api = ValorantAPI(api_key=settings.henrik_api_key, base_url=settings.henrik_api_base)
            resp = await api.get_match(args.match_id)
            puuid = get_player_puuid(resp, args.player_name or "Player", args.player_tag or "BR1")
            if puuid:
                meta = parse_match(resp, puuid)
                round_metas = meta.rounds
                map_name = meta.map_name
                print(f"  Mapa: {map_name} | {len(round_metas)} rounds")
            else:
                print(c("  AVISO: Jogador nao encontrado na API. Usando estimativas.", YEL))
        except Exception as e:
            print(c(f"  AVISO: Falha na API ({e}). Usando estimativas.", YEL))

    # ── Estimar rounds ─────────────────────────────────────────────────────────
    from services.round_timer import estimate_rounds, clamp_to_video
    num_rounds = len(round_metas) if round_metas else (args.max_rounds or 24)
    windows = estimate_rounds(video_duration, num_rounds)
    windows = clamp_to_video(windows, video_duration)

    if args.max_rounds:
        windows = windows[:args.max_rounds]
        round_metas = round_metas[:args.max_rounds]

    print(f"\n  Rounds a analisar: {len(windows)}")
    print(f"  Frames por round : {settings.max_frames_per_round} (intervalo: {settings.frame_interval_seconds}s)")

    # ── Serviços ──────────────────────────────────────────────────────────────
    if args.mock_llm:
        from unittest.mock import AsyncMock, MagicMock
        llm = MagicMock()
        llm.get_verdict = AsyncMock(return_value={
            "verdict": "NEUTRAL", "confidence": 0.6,
            "reasoning": "IA mockada — sem Groq API.",
            "lesson": "Configure GROQ_API_KEY para analise real.",
            "alternative_action": None,
        })
        llm.generate_report = AsyncMock(return_value={
            "overall_score": 0.7,
            "top_strengths": ["Dados insuficientes para avaliar pontos fortes"],
            "top_improvements": [{"area": "Geral", "issue": "Use --mock-llm=False para analise real",
                                   "pro_comparison": "N/A", "drill": "Configure GROQ_API_KEY"}],
            "scores_by_category": {"mechanics": 0.7, "decisions": 0.7, "economy": 0.7, "utility": 0.7, "positioning": 0.7},
            "coaching_summary": "Analise mockada. Configure a Groq API para resultados reais.",
        })
    else:
        from services.llm_client import LLMClient
        llm = LLMClient(api_key=settings.groq_api_key, model=settings.groq_model)

    from services.vision_analyzer import VisionAnalyzer
    from services.verdict_engine import VerdictEngine
    from services.frame_synthesizer import synthesize_actions, pick_key_actions
    from services.match_parser import RoundMeta as RM
    from models.round import MatchAnalysis, RoundAnalysis

    vision = VisionAnalyzer(host=settings.ollama_host, model=settings.ollama_vision_model)
    verdict_engine = VerdictEngine(llm, settings.confidence_threshold_rules)

    match = MatchAnalysis(
        match_id=args.match_id or "local-test",
        player_name=f"{args.player_name or 'Player'}#{args.player_tag or 'BR1'}",
        agent=args.agent,
        map_name=map_name,
        analysis_status="processing",
    )

    upload_dir = settings.upload_dir
    vod_id = "cli_test"
    os.makedirs(os.path.join(upload_dir, vod_id), exist_ok=True)

    # ── Loop de rounds ────────────────────────────────────────────────────────
    header(f"Analisando {len(windows)} rounds")
    total_verdicts = {"SKILL": 0, "LUCKY": 0, "MISTAKE": 0, "NEUTRAL": 0}
    t0 = time.time()

    for idx, window in enumerate(windows):
        round_num = window.round_num
        if idx < len(round_metas):
            rmeta = round_metas[idx]
        else:
            rmeta = RM(
                round_num=round_num,
                side="attack" if round_num <= 12 else "defense",
                economy_type="pistol" if round_num in (1, 13) else "full_buy",
                round_won=False, win_condition="Elimination",
                loadout_value=0, remaining_credits=0, spent_credits=0,
                weapon_name="Vandal", armor_name="none",
                kills=0, deaths=0, assists=0, damage_dealt=0,
            )

        print(f"\n{BOLD}Round {round_num:02d}{RESET} | {rmeta.side.upper():<8} | {rmeta.economy_type.replace('_',' ').upper():<12} | {window.analysis_start:.0f}s-{window.end_sec:.0f}s")

        round_analysis = RoundAnalysis(
            round_num=round_num,
            side=rmeta.side,
            economy_type=rmeta.economy_type,
            round_won=rmeta.round_won,
        )

        # Extrai frames
        frames_dir = os.path.join(upload_dir, vod_id, f"round_{round_num:02d}")
        os.makedirs(frames_dir, exist_ok=True)

        try:
            frame_paths = extractor.extract_frames(
                args.video, frames_dir,
                round_start=window.analysis_start,
                round_end=window.end_sec,
            )
            print(f"  {len(frame_paths)} frames extraidos", end="")
        except Exception as e:
            print(c(f"  ERRO na extracao de frames: {e}", RED))
            match.rounds.append(round_analysis)
            continue

        if not frame_paths:
            print(c("  Sem frames — round ignorado", GRY))
            match.rounds.append(round_analysis)
            continue

        # Analisa com Ollama
        frame_analyses = []
        print(f" | analisando com {settings.ollama_vision_model}...", end="", flush=True)
        for fp in frame_paths:
            try:
                fa = await vision.analyze_frame(fp, {
                    "agent": args.agent,
                    "round_num": round_num,
                    "side": rmeta.side,
                    "economy_type": rmeta.economy_type,
                })
                frame_analyses.append(fa)
            except Exception:
                continue
        print(f" {len(frame_analyses)} ok")

        # Sintetiza frames → Actions
        actions = synthesize_actions(
            frames=frame_analyses,
            round_num=round_num,
            side=rmeta.side,
            economy=rmeta.economy_type,
            loadout_value=rmeta.loadout_value,
            agent=args.agent,
            weapon=rmeta.weapon_name,
            frame_interval_sec=settings.frame_interval_seconds,
            analysis_start_sec=window.analysis_start,
        )
        key_actions = pick_key_actions(actions, max_actions=5)
        round_analysis.actions = key_actions

        # Vereditos
        for action in key_actions:
            try:
                verdict = await verdict_engine.evaluate(action.model_dump(), rmeta.round_won)
                round_analysis.verdicts.append(verdict)
                v = verdict.verdict.value
                total_verdicts[v] = total_verdicts.get(v, 0) + 1
                color = VERDICT_COLOR.get(v, GRY)
                src = "regra" if "RULE" in verdict.source.value else "IA"
                print(f"  {c(f'[{v}]', color)} {action.action_detail[:50]} ({src})")
                if verdict.lesson:
                    print(f"    {BOLD}Licao:{RESET} {verdict.lesson[:80]}")
            except Exception as e:
                print(c(f"  Erro veredito: {e}", GRY))

        match.rounds.append(round_analysis)

    elapsed = time.time() - t0

    # ── Relatório ─────────────────────────────────────────────────────────────
    header("Gerando Relatorio de Coaching")

    try:
        from services.knowledge_base import KnowledgeBase
        from services.report_generator import ReportGenerator
        kb = KnowledgeBase(persist_path=settings.chroma_persist_path, ollama_host=settings.ollama_host)
        generator = ReportGenerator(llm_client=llm, knowledge_base=kb)
        report = await generator.generate(match)
    except Exception as e:
        print(c(f"Erro no relatorio: {e}", RED))
        report = None

    # ── Resumo ────────────────────────────────────────────────────────────────
    header("Resumo da Analise")
    print(f"  Rounds analisados : {len(match.rounds)}")
    print(f"  Tempo total       : {elapsed:.1f}s")
    print(f"\n  Distribuicao de Vereditos:")
    for v, count in total_verdicts.items():
        color = VERDICT_COLOR.get(v, GRY)
        bar = "#" * count
        print(f"    {c(f'{v:<8}', color)} {bar} ({count})")

    if report:
        score = int(report.get("overall_score", 0) * 100)
        print(f"\n  Score Geral: {c(str(score), GRN)}/100")
        if report.get("coaching_summary"):
            print(f"\n  Coach diz: {report['coaching_summary']}")
        if report.get("top_improvements"):
            print(f"\n  Top Melhorias:")
            for i, imp in enumerate(report["top_improvements"], 1):
                print(f"    {i}. {BOLD}{imp['area']}{RESET}: {imp['issue']}")
                print(f"       Drill: {c(imp['drill'], GRN)}")

    # Salva JSON
    if args.output:
        result = {
            "match": match.model_dump(),
            "report": report,
            "stats": {"elapsed_seconds": elapsed, "verdict_distribution": total_verdicts},
        }
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
        print(f"\n  Resultado salvo em: {args.output}")

    print(f"\n{BOLD}{'='*60}{RESET}")
    print("  Analise concluida!")
    print(f"{BOLD}{'='*60}{RESET}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analisa um VOD de Valorant end-to-end.")
    parser.add_argument("--video",       required=True,  help="Caminho para o arquivo de video")
    parser.add_argument("--agent",       required=True,  help="Agente jogado (ex: Jett)")
    parser.add_argument("--player-name", default="Player", help="Nome do jogador (sem tag)")
    parser.add_argument("--player-tag",  default="BR1",    help="Tag do jogador")
    parser.add_argument("--match-id",    default=None,     help="Match ID da Henrik API")
    parser.add_argument("--max-rounds",  type=int, default=None, help="Limitar N rounds (teste)")
    parser.add_argument("--mock-llm",    action="store_true",    help="Usar LLM mockado")
    parser.add_argument("--output",      default=None,     help="Salvar resultado em JSON")
    args = parser.parse_args()
    asyncio.run(run(args))
