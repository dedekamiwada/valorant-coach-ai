"""
Testes unitários do VerdictEngine — camada de regras determinísticas.
Roda sem Groq, Ollama ou ChromaDB (mock do LLM client).
Uso: cd backend && pytest tests/test_verdict_engine.py -v
"""
import sys
import os
import pytest
import asyncio

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unittest.mock import AsyncMock, MagicMock
from models.verdict import VerdictType, VerdictSource
from services.verdict_engine import VerdictEngine


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_engine() -> VerdictEngine:
    llm_mock = MagicMock()
    llm_mock.get_verdict = AsyncMock(return_value={
        "verdict": "NEUTRAL",
        "confidence": 0.5,
        "reasoning": "IA mock retornou NEUTRAL",
        "lesson": None,
        "alternative_action": None,
    })
    return VerdictEngine(llm_client=llm_mock, confidence_threshold=0.75)


def make_action(
    action_type: str = "hold",
    hp: int = 100,
    economy: str = "full_buy",
    loadout_value: int = 3900,
    side: str = "attack",
    round_num: int = 5,
    utility_state: str = "none",
    situation: str = "mid",
) -> dict:
    return {
        "action_type": action_type,
        "hp_at_moment": hp,
        "economy": economy,
        "loadout_value": loadout_value,
        "side": side,
        "round_num": round_num,
        "utility_state": utility_state,
        "situation": situation,
        "action_detail": "ação de teste",
        "agent": "Jett",
    }


# ── HP Rules ─────────────────────────────────────────────────────────────────

class TestHPRules:
    def test_critical_hp_peek_round_lost_is_mistake(self):
        engine = make_engine()
        action = make_action(action_type="aggressive_peek", hp=20)
        result = engine._apply_rules(action, round_won=False)
        assert result["verdict"] == "MISTAKE"
        assert result["confidence"] >= 0.85

    def test_critical_hp_peek_round_won_is_still_mistake(self):
        """Regra aplica MISTAKE; o evaluate() converte para LUCKY se ganhou."""
        engine = make_engine()
        action = make_action(action_type="aggressive_peek", hp=20)
        result = engine._apply_rules(action, round_won=True)
        # A regra base retorna MISTAKE — o evaluate() faz a conversão para LUCKY
        assert result["verdict"] == "MISTAKE"

    def test_evaluate_converts_mistake_to_lucky_on_win(self):
        async def run():
            engine = make_engine()
            action = make_action(action_type="aggressive_peek", hp=20)
            verdict = await engine.evaluate(action, round_won=True)
            assert verdict.verdict == VerdictType.LUCKY
            assert verdict.source == VerdictSource.RULE_BASED
        asyncio.run(run())

    def test_evaluate_mistake_on_loss(self):
        async def run():
            engine = make_engine()
            action = make_action(action_type="aggressive_peek", hp=20)
            verdict = await engine.evaluate(action, round_won=False)
            assert verdict.verdict == VerdictType.MISTAKE
            assert verdict.source == VerdictSource.RULE_BASED
        asyncio.run(run())

    def test_low_hp_peek_is_mistake(self):
        engine = make_engine()
        action = make_action(action_type="aggressive_peek", hp=45)
        result = engine._apply_rules(action, round_won=False)
        assert result["verdict"] == "MISTAKE"
        assert result["confidence"] >= 0.75

    def test_full_hp_peek_passes_to_ai(self):
        """HP cheio não deve acionar regras de HP — deve cair para Camada 2."""
        engine = make_engine()
        action = make_action(action_type="hold", hp=100)
        result = engine._apply_rules(action, round_won=True)
        # Hold não tem regra de HP — confidence baixa, passa para AI
        assert result["confidence"] < 0.75


# ── Economy Rules ─────────────────────────────────────────────────────────────

class TestEconomyRules:
    def test_eco_overspend_is_mistake(self):
        engine = make_engine()
        action = make_action(economy="eco", loadout_value=2000)  # acima do limite 800
        result = engine._apply_rules(action, round_won=False)
        assert result["verdict"] == "MISTAKE"
        assert result["confidence"] >= 0.75

    def test_eco_correct_spend_no_rule(self):
        engine = make_engine()
        action = make_action(economy="eco", loadout_value=500)  # dentro do limite
        result = engine._apply_rules(action, round_won=False)
        # Nenhuma regra deve ser acionada com alta confidence
        assert result["confidence"] < 0.75

    def test_force_buy_overspend_is_mistake(self):
        engine = make_engine()
        action = make_action(economy="force_buy", loadout_value=4500)  # acima de 2500
        result = engine._apply_rules(action, round_won=False)
        assert result["verdict"] == "MISTAKE"

    def test_full_buy_no_limit(self):
        engine = make_engine()
        action = make_action(economy="full_buy", loadout_value=9000)
        result = engine._apply_rules(action, round_won=False)
        # full_buy não tem limite — não deve retornar MISTAKE por economia
        assert result.get("verdict") != "MISTAKE" or result["confidence"] < 0.75


# ── Utility Rules ──────────────────────────────────────────────────────────────

class TestUtilityRules:
    def test_flash_before_peek_is_skill(self):
        engine = make_engine()
        action = make_action(action_type="peek", utility_state="flash_grenade")
        result = engine._apply_rules(action, round_won=True)
        assert result["verdict"] == "SKILL"
        assert result["confidence"] >= 0.75

    def test_peek_without_utility_is_neutral(self):
        engine = make_engine()
        action = make_action(action_type="peek", utility_state="none")
        result = engine._apply_rules(action, round_won=True)
        # Utility NEUTRAL mas confidence abaixo do threshold — vai para AI
        if result["confidence"] >= 0.75:
            assert result["verdict"] == "NEUTRAL"
        else:
            assert result["confidence"] < 0.75


# ── Positioning Rules ─────────────────────────────────────────────────────────

class TestPositioningRules:
    def test_double_peek_uncoordinated_is_mistake(self):
        engine = make_engine()
        action = make_action(action_type="peek")
        action["double_peek"] = True
        action["coordinated"] = False
        result = engine._apply_rules(action, round_won=False)
        assert result["verdict"] == "MISTAKE"
        assert result["confidence"] >= 0.75

    def test_over_aggression_defense_solo_is_mistake(self):
        engine = make_engine()
        action = make_action(action_type="aggressive_peek", side="defense", hp=60)
        action["teammates_nearby"] = 0
        result = engine._apply_rules(action, round_won=False)
        assert result["verdict"] == "MISTAKE"


# ── AI Fallback ───────────────────────────────────────────────────────────────

class TestAIFallback:
    def test_inconclusive_rule_calls_ai(self):
        async def run():
            llm_mock = MagicMock()
            llm_mock.get_verdict = AsyncMock(return_value={
                "verdict": "NEUTRAL",
                "confidence": 0.6,
                "reasoning": "Off-angle situacional",
                "lesson": None,
                "alternative_action": None,
            })
            engine = VerdictEngine(llm_client=llm_mock)
            action = make_action(action_type="hold", hp=100)  # sem regra definida
            verdict = await engine.evaluate(action, round_won=True)
            assert llm_mock.get_verdict.called
            assert verdict.source == VerdictSource.AI_EVALUATED
        asyncio.run(run())

    def test_ai_verdict_parsed_correctly(self):
        async def run():
            llm_mock = MagicMock()
            llm_mock.get_verdict = AsyncMock(return_value={
                "verdict": "SKILL",
                "confidence": 0.9,
                "reasoning": "Ação excelente",
                "lesson": None,
                "alternative_action": None,
            })
            engine = VerdictEngine(llm_client=llm_mock)
            action = make_action(action_type="idle")
            verdict = await engine.evaluate(action, round_won=True)
            assert verdict.verdict == VerdictType.SKILL
            assert verdict.confidence == 0.9
        asyncio.run(run())


# ── Tabela de Decisão (da arquitetura) ────────────────────────────────────────

class TestDecisionTable:
    """Testa os cenários da tabela de decisão do documento de arquitetura."""

    def test_peek_20hp_eco_lost_is_mistake(self):
        async def run():
            engine = make_engine()
            action = make_action(action_type="aggressive_peek", hp=20, economy="eco")
            verdict = await engine.evaluate(action, round_won=False)
            assert verdict.verdict == VerdictType.MISTAKE
        asyncio.run(run())

    def test_peek_20hp_eco_won_is_lucky(self):
        async def run():
            engine = make_engine()
            action = make_action(action_type="aggressive_peek", hp=20, economy="eco")
            verdict = await engine.evaluate(action, round_won=True)
            assert verdict.verdict == VerdictType.LUCKY
        asyncio.run(run())

    def test_flash_peek_full_buy_won_is_skill(self):
        async def run():
            engine = make_engine()
            action = make_action(action_type="peek", economy="full_buy", utility_state="flash_grenade")
            verdict = await engine.evaluate(action, round_won=True)
            assert verdict.verdict == VerdictType.SKILL
        asyncio.run(run())

    def test_flash_peek_full_buy_lost_still_skill(self):
        """Boa decisão mesmo perdendo o round."""
        async def run():
            engine = make_engine()
            action = make_action(action_type="peek", economy="full_buy", utility_state="flash_grenade")
            verdict = await engine.evaluate(action, round_won=False)
            # Flash antes do peek = SKILL independente do resultado
            assert verdict.verdict == VerdictType.SKILL
        asyncio.run(run())
