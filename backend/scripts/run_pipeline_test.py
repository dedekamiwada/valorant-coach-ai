"""
CLI para testar o pipeline completo com dados simulados — sem VOD, sem GPU.
Demonstra o fluxo completo: ação → veredito → relatório.

Uso:
    # Com Groq real (precisa de .env):
    python scripts/run_pipeline_test.py

    # Com LLM mockado (sem API key):
    python scripts/run_pipeline_test.py --mock-llm
"""
import sys
import os
import asyncio
import argparse
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


SAMPLE_ACTIONS = [
    {
        "round_num": 1, "side": "attack", "economy": "full_buy", "round_won": True,
        "actions": [
            {"hp_at_moment": 100, "action_type": "peek",           "action_detail": "peek no A main",      "utility_state": "flash_grenade", "situation": "early",     "loadout_value": 3900},
            {"hp_at_moment": 85,  "action_type": "use_utility",    "action_detail": "molly no default",    "utility_state": "molotov",       "situation": "post_plant","loadout_value": 3900},
        ]
    },
    {
        "round_num": 2, "side": "attack", "economy": "eco", "round_won": True,
        "actions": [
            {"hp_at_moment": 20,  "action_type": "aggressive_peek","action_detail": "peek no B cat com 20HP","utility_state": "none",          "situation": "mid",       "loadout_value": 500},
        ]
    },
    {
        "round_num": 3, "side": "defense", "economy": "full_buy", "round_won": False,
        "actions": [
            {"hp_at_moment": 100, "action_type": "aggressive_peek","action_detail": "peek solo no A long", "utility_state": "none",          "situation": "mid",       "loadout_value": 3900},
            {"hp_at_moment": 100, "action_type": "peek",           "action_detail": "double peek com A", "utility_state": "none",            "situation": "mid",       "loadout_value": 3900},
        ]
    },
    {
        "round_num": 4, "side": "attack", "economy": "eco", "round_won": False,
        "actions": [
            {"hp_at_moment": 100, "action_type": "hold",           "action_detail": "save clássico",       "utility_state": "none",          "situation": "late",      "loadout_value": 500},
        ]
    },
    {
        "round_num": 5, "side": "attack", "economy": "full_buy", "round_won": True,
        "actions": [
            {"hp_at_moment": 100, "action_type": "use_utility",    "action_detail": "sova recon bolt",     "utility_state": "recon_bolt",    "situation": "early",     "loadout_value": 4100},
            {"hp_at_moment": 100, "action_type": "peek",           "action_detail": "peek com info do recon","utility_state": "none",         "situation": "mid",       "loadout_value": 4100},
        ]
    },
]

VERDICT_COLORS = {
    "SKILL":   "\033[92m",
    "LUCKY":   "\033[93m",
    "MISTAKE": "\033[91m",
    "NEUTRAL": "\033[37m",
}
RESET = "\033[0m"
BOLD  = "\033[1m"


def colored(text: str, color: str) -> str:
    return f"{color}{text}{RESET}"


async def run(use_mock_llm: bool):
    from models.round import MatchAnalysis, RoundAnalysis
    from models.action import Action
    from services.verdict_engine import VerdictEngine

    if use_mock_llm:
        from unittest.mock import AsyncMock, MagicMock
        llm = MagicMock()
        llm.get_verdict = AsyncMock(return_value={
            "verdict": "NEUTRAL",
            "confidence": 0.65,
            "reasoning": "Ação situacional — análise de IA mockada.",
            "lesson": "Avalie cada situação individualmente.",
            "alternative_action": None,
        })
        llm.generate_report = AsyncMock(return_value={
            "overall_score": 0.71,
            "top_strengths": ["Boa economy awareness", "Flash usage consistente"],
            "top_improvements": [
                {
                    "area": "HP Awareness",
                    "issue": "Peeks com HP crítico (abaixo de 30)",
                    "pro_comparison": "TenZ sempre verifica HP antes do dash — nunca duela abaixo de 50HP sem setup",
                    "drill": "Antes de cada peek, pause 1 segundo, cheque HP. Se < 50, reposicione ou peça flash.",
                }
            ],
            "scores_by_category": {
                "mechanics": 0.80, "decisions": 0.65,
                "economy": 0.75, "utility": 0.70, "positioning": 0.65,
            },
            "coaching_summary": "Bom fundamento mecânico. O maior problema é tomar decisões de risco com HP baixo — isso vai ser inconsistente a longo prazo.",
        })
        kb_mock = MagicMock()
        kb_mock.count = MagicMock(return_value=0)
    else:
        from dotenv import load_dotenv
        load_dotenv()
        from config import get_settings
        from services.llm_client import LLMClient
        from services.knowledge_base import KnowledgeBase
        settings = get_settings()
        llm = LLMClient(api_key=settings.groq_api_key, model=settings.groq_model)
        kb_mock = None

    match = MatchAnalysis(
        match_id="demo-001",
        player_name="SeuNome#BR1",
        agent="Jett",
        map_name="Ascent",
        analysis_status="completed",
    )

    engine = VerdictEngine(llm_client=llm)

    print(f"\n{BOLD}{'='*60}{RESET}")
    print(f"{BOLD}  Valorant VOD Analyzer — Pipeline Demo{RESET}")
    print(f"{BOLD}{'='*60}{RESET}")
    print(f"  Jogador : {match.player_name}")
    print(f"  Agente  : {match.agent}")
    print(f"  Mapa    : {match.map_name}")
    print(f"  LLM     : {'[MOCK]' if use_mock_llm else 'Groq API'}")
    print(f"{'='*60}\n")

    for round_info in SAMPLE_ACTIONS:
        round_data = RoundAnalysis(
            round_num=round_info["round_num"],
            side=round_info["side"],
            economy_type=round_info["economy"],
            round_won=round_info["round_won"],
        )

        win_str = "WIN" if round_data.round_won else "LOSS"
        print(f"{BOLD}Round {round_data.round_num}{RESET} | {round_data.side.upper()} | {round_data.economy_type.replace('_', ' ').upper()} | {win_str}")

        for a_data in round_info["actions"]:
            action = Action(
                frame_index=0,
                timestamp_seconds=0,
                agent=match.agent,
                round_num=round_data.round_num,
                side=round_data.side,
                economy=round_data.economy_type,
                **a_data,
            )
            round_data.actions.append(action)

            verdict = await engine.evaluate(action.model_dump(), round_data.round_won)
            round_data.verdicts.append(verdict)

            color = VERDICT_COLORS.get(verdict.verdict.value, RESET)
            badge = colored(f"[{verdict.verdict.value}]", color)
            src = "regra" if "RULE" in verdict.source.value else "IA"
            print(f"  {badge} {action.action_detail} (HP:{action.hp_at_moment}) [{src}]")
            print(f"    {colored(verdict.reasoning, VERDICT_COLORS.get(verdict.verdict.value, RESET))}")
            if verdict.lesson:
                print(f"    {BOLD}Lição:{RESET} {verdict.lesson}")

        match.rounds.append(round_data)
        print()

    # Gerar relatório
    print(f"{BOLD}{'='*60}{RESET}")
    print(f"{BOLD}  Gerando Relatório...{RESET}")
    print(f"{BOLD}{'='*60}{RESET}\n")

    from services.report_generator import ReportGenerator

    if use_mock_llm:
        kb = kb_mock
    else:
        from config import get_settings
        from services.knowledge_base import KnowledgeBase
        settings = get_settings()
        kb = KnowledgeBase(persist_path=settings.chroma_persist_path, ollama_host=settings.ollama_host)

    generator = ReportGenerator(llm_client=llm, knowledge_base=kb)
    report = await generator.generate(match)

    score_pct = int(report.get("overall_score", 0) * 100)
    print(f"  {BOLD}Score Geral:{RESET} {colored(str(score_pct), VERDICT_COLORS['SKILL'])}/100\n")

    if report.get("top_strengths"):
        print(f"  {BOLD}Pontos Fortes:{RESET}")
        for s in report["top_strengths"]:
            print(f"    {colored('+', VERDICT_COLORS['SKILL'])} {s}")
        print()

    if report.get("top_improvements"):
        print(f"  {BOLD}Top Melhorias:{RESET}")
        for i, imp in enumerate(report["top_improvements"], 1):
            print(f"\n  {i}. {BOLD}{imp['area']}{RESET}")
            print(f"     Problema : {imp['issue']}")
            print(f"     Pro Way  : {colored(imp['pro_comparison'], VERDICT_COLORS['LUCKY'])}")
            print(f"     Drill    : {colored(imp['drill'], VERDICT_COLORS['SKILL'])}")

    if report.get("scores_by_category"):
        print(f"\n  {BOLD}Scores por Categoria:{RESET}")
        for cat, val in report["scores_by_category"].items():
            bar_len = int(val * 20)
            bar = "#" * bar_len + "-" * (20 - bar_len)
            pct = int(val * 100)
            color = VERDICT_COLORS["SKILL"] if pct >= 70 else (VERDICT_COLORS["LUCKY"] if pct >= 50 else VERDICT_COLORS["MISTAKE"])
            print(f"    {cat:<15} {colored(bar, color)} {pct}")

    if report.get("coaching_summary"):
        print(f"\n  {BOLD}Resumo:{RESET}")
        print(f"    {report['coaching_summary']}")

    print(f"\n{BOLD}{'='*60}{RESET}")
    print("  Pipeline concluído com sucesso!")
    print(f"{BOLD}{'='*60}{RESET}\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock-llm", action="store_true", help="Usa LLM mockado (sem API key)")
    args = parser.parse_args()
    asyncio.run(run(use_mock_llm=args.mock_llm))
