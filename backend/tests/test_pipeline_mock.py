"""
Teste de integração do pipeline completo usando dados mockados.
Simula um jogo de 5 rounds sem precisar de VOD real, Groq, Ollama ou ChromaDB.
Uso: cd backend && pytest tests/test_pipeline_mock.py -v
"""
import sys, os
import asyncio
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unittest.mock import AsyncMock, MagicMock, patch
from models.round import MatchAnalysis, RoundAnalysis
from models.action import Action, FrameAnalysis, SpikeStatus, RoundPhase
from models.verdict import Verdict, VerdictType, VerdictSource
from services.verdict_engine import VerdictEngine
from services.report_generator import ReportGenerator


# ── Fixtures ──────────────────────────────────────────────────────────────────

def make_mock_llm(verdict: str = "SKILL"):
    llm = MagicMock()
    llm.get_verdict = AsyncMock(return_value={
        "verdict": verdict,
        "confidence": 0.8,
        "reasoning": f"Mock: {verdict}",
        "lesson": None if verdict == "SKILL" else "Aprenda com este erro.",
        "alternative_action": None,
    })
    llm.generate_report = AsyncMock(return_value={
        "overall_score": 0.72,
        "top_strengths": ["Boa economia", "Utility usage consistente"],
        "top_improvements": [
            {
                "area": "Posicionamento",
                "issue": "Peeks com HP baixo",
                "pro_comparison": "TenZ só faz dash com HP cheio",
                "drill": "Pratique o hábito de verificar HP antes de cada peek",
            }
        ],
        "scores_by_category": {
            "mechanics": 0.75,
            "decisions": 0.70,
            "economy": 0.80,
            "utility": 0.65,
            "positioning": 0.68,
        },
        "coaching_summary": "Bom desempenho geral. Foque em HP awareness e utility timing.",
    })
    return llm


def make_mock_kb(empty: bool = False):
    kb = MagicMock()
    kb.count = MagicMock(return_value=0 if empty else 10)
    kb.find_similar = MagicMock(return_value=[] if empty else [
        {
            "document": "TenZ (Jett, full_buy, attack) em situação post_plant...",
            "metadata": {
                "pro": "TenZ",
                "agent": "Jett",
                "map": "Ascent",
                "side": "attack",
                "situation": "post_plant",
                "verdict": "SKILL",
                "lesson": None,
            },
            "similarity": 0.91,
        }
    ])
    return kb


def make_frame_analysis(**kwargs) -> FrameAnalysis:
    defaults = {
        "player_position": "B site",
        "action_type": "peek",
        "action_detail": "peek no ângulo padrão",
        "hp_visible": 100,
        "utility_used_now": None,
        "enemies_visible": 1,
        "spike_status": SpikeStatus.NONE,
        "round_phase": RoundPhase.MID,
    }
    defaults.update(kwargs)
    return FrameAnalysis(**defaults)


def make_action(round_num: int, frame_index: int, **kwargs) -> Action:
    defaults = {
        "frame_index": frame_index,
        "timestamp_seconds": frame_index * 2.0,
        "agent": "Jett",
        "hp_at_moment": 100,
        "economy": "full_buy",
        "loadout_value": 3900,
        "action_type": "peek",
        "action_detail": "peek padrão",
        "utility_state": "none",
        "situation": "mid",
        "side": "attack",
        "round_num": round_num,
    }
    defaults.update(kwargs)
    return Action(**defaults)


def build_match(num_rounds: int = 5) -> MatchAnalysis:
    match = MatchAnalysis(
        match_id="test-match-001",
        player_name="TestPlayer",
        agent="Jett",
        map_name="Ascent",
        analysis_status="completed",
    )

    scenarios = [
        # (hp, action_type, economy, loadout, round_won)
        (100, "peek",           "full_buy",  3900, True),   # Round 1 — SKILL esperado
        (20,  "aggressive_peek","eco",       500,  True),   # Round 2 — LUCKY esperado
        (20,  "aggressive_peek","eco",       500,  False),  # Round 3 — MISTAKE esperado
        (100, "peek",           "eco",       2000, False),  # Round 4 — MISTAKE (overspend eco)
        (100, "hold",           "full_buy",  3900, True),   # Round 5 — AI avalia (NEUTRAL mock)
    ]

    for i, (hp, action_type, economy, loadout, round_won) in enumerate(scenarios, 1):
        round_data = RoundAnalysis(
            round_num=i,
            side="attack",
            economy_type=economy,
            round_won=round_won,
        )
        action = make_action(
            round_num=i,
            frame_index=0,
            hp_at_moment=hp,
            action_type=action_type,
            economy=economy,
            loadout_value=loadout,
        )
        round_data.actions.append(action)
        match.rounds.append(round_data)

    return match


# ── Testes ────────────────────────────────────────────────────────────────────

class TestVerdictEngineIntegration:
    """Testa o VerdictEngine contra cenários realistas de ação."""

    def test_full_buy_clean_peek_is_skill_or_neutral(self):
        async def run():
            engine = VerdictEngine(make_mock_llm("NEUTRAL"))
            action = make_action(1, 0, hp_at_moment=100, action_type="peek", economy="full_buy")
            verdict = await engine.evaluate(action.model_dump(), round_won=True)
            assert verdict.verdict in (VerdictType.SKILL, VerdictType.NEUTRAL)
        asyncio.run(run())

    def test_eco_peek_20hp_won_is_lucky(self):
        async def run():
            engine = VerdictEngine(make_mock_llm())
            action = make_action(2, 0, hp_at_moment=20, action_type="aggressive_peek", economy="eco")
            verdict = await engine.evaluate(action.model_dump(), round_won=True)
            assert verdict.verdict == VerdictType.LUCKY
            assert verdict.source == VerdictSource.RULE_BASED
        asyncio.run(run())

    def test_eco_peek_20hp_lost_is_mistake(self):
        async def run():
            engine = VerdictEngine(make_mock_llm())
            action = make_action(3, 0, hp_at_moment=20, action_type="aggressive_peek", economy="eco")
            verdict = await engine.evaluate(action.model_dump(), round_won=False)
            assert verdict.verdict == VerdictType.MISTAKE
            assert verdict.source == VerdictSource.RULE_BASED
        asyncio.run(run())

    def test_eco_overspend_is_mistake(self):
        async def run():
            engine = VerdictEngine(make_mock_llm())
            action = make_action(4, 0, hp_at_moment=100, economy="eco", loadout_value=2000)
            verdict = await engine.evaluate(action.model_dump(), round_won=False)
            assert verdict.verdict == VerdictType.MISTAKE
        asyncio.run(run())

    def test_rule_based_has_lesson(self):
        async def run():
            engine = VerdictEngine(make_mock_llm())
            action = make_action(1, 0, hp_at_moment=20, action_type="aggressive_peek")
            verdict = await engine.evaluate(action.model_dump(), round_won=False)
            assert verdict.lesson is not None
            assert len(verdict.lesson) > 10
        asyncio.run(run())


class TestReportGeneratorIntegration:
    """Testa a geração de relatório com match mockada."""

    def test_report_has_required_fields(self):
        async def run():
            llm = make_mock_llm()
            kb = make_mock_kb()
            generator = ReportGenerator(llm_client=llm, knowledge_base=kb)
            match = build_match()

            # Adiciona vereditos nos rounds
            engine = VerdictEngine(make_mock_llm())
            for round_data in match.rounds:
                for action in round_data.actions:
                    v = await engine.evaluate(action.model_dump(), round_data.round_won)
                    round_data.verdicts.append(v)

            report = await generator.generate(match)

            assert "overall_score" in report
            assert "top_improvements" in report
            assert "top_strengths" in report
            assert "scores_by_category" in report
            assert "coaching_summary" in report
            assert report["match_id"] == "test-match-001"
            assert report["agent"] == "Jett"
        asyncio.run(run())

    def test_report_with_empty_kb(self):
        async def run():
            llm = make_mock_llm()
            kb = make_mock_kb(empty=True)
            generator = ReportGenerator(llm_client=llm, knowledge_base=kb)
            match = build_match(num_rounds=2)

            report = await generator.generate(match)
            assert "overall_score" in report
        asyncio.run(run())

    def test_match_summary_verdict_counts(self):
        generator = ReportGenerator(
            llm_client=make_mock_llm(),
            knowledge_base=make_mock_kb(),
        )
        match = build_match()

        # Adiciona vereditos manualmente
        for i, round_data in enumerate(match.rounds):
            verdicts_map = [
                VerdictType.SKILL, VerdictType.LUCKY,
                VerdictType.MISTAKE, VerdictType.MISTAKE, VerdictType.NEUTRAL
            ]
            v = Verdict(
                verdict=verdicts_map[i],
                confidence=0.8,
                reasoning="test",
                source=VerdictSource.RULE_BASED,
            )
            round_data.verdicts.append(v)

        summary = generator._summarize_match(match)

        assert summary["verdict_distribution"]["SKILL"] == 1
        assert summary["verdict_distribution"]["LUCKY"] == 1
        assert summary["verdict_distribution"]["MISTAKE"] == 2
        assert summary["verdict_distribution"]["NEUTRAL"] == 1
        assert summary["total_actions_analyzed"] == 5


class TestModelParsing:
    """Testa que os modelos Pydantic parseiam corretamente."""

    def test_frame_analysis_defaults(self):
        fa = make_frame_analysis()
        assert fa.enemies_visible == 1
        assert fa.spike_status == SpikeStatus.NONE

    def test_match_analysis_roundtrip(self):
        match = build_match()
        data = match.model_dump()
        restored = MatchAnalysis(**data)
        assert restored.match_id == match.match_id
        assert len(restored.rounds) == len(match.rounds)

    def test_verdict_enum_values(self):
        for v in VerdictType:
            assert v.value in ("SKILL", "LUCKY", "MISTAKE", "NEUTRAL")
