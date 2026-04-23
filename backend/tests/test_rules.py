"""
Testes das funções utilitárias das regras base.
Roda sem dependências externas.
Uso: cd backend && pytest tests/test_rules.py -v
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rules.hp_thresholds import get_hp_rule
from rules.economy_rules import classify_economy, ECONOMY_RULES
from rules.utility_rules import evaluate_utility_usage
from rules.positioning_rules import evaluate_positioning


class TestHPThresholds:
    def test_hp_10_is_critical(self):
        r = get_hp_rule(10)
        assert r["label"] == "critical"
        assert r["aggressive_peek_verdict"] == "MISTAKE"

    def test_hp_30_is_critical(self):
        r = get_hp_rule(30)
        assert r["label"] == "critical"

    def test_hp_31_is_low(self):
        r = get_hp_rule(31)
        assert r["label"] == "low"

    def test_hp_50_is_low(self):
        r = get_hp_rule(50)
        assert r["label"] == "low"

    def test_hp_51_is_medium(self):
        r = get_hp_rule(51)
        assert r["label"] == "medium"

    def test_hp_100_is_full(self):
        r = get_hp_rule(100)
        assert r["label"] == "full"
        assert r["aggressive_peek_verdict"] == "SKILL"

    def test_lesson_exists_for_low_hp(self):
        r = get_hp_rule(20)
        assert r["lesson"] is not None


class TestEconomyClassification:
    def test_pistol_round_1(self):
        assert classify_economy(credits=800, spent=0, round_num=1) == "pistol"

    def test_pistol_round_13(self):
        assert classify_economy(credits=800, spent=0, round_num=13) == "pistol"

    def test_eco_round(self):
        assert classify_economy(credits=2400, spent=500, round_num=5) == "eco"

    def test_force_buy(self):
        assert classify_economy(credits=2400, spent=2000, round_num=5) == "force_buy"

    def test_half_buy(self):
        assert classify_economy(credits=5000, spent=3000, round_num=7) == "half_buy"

    def test_full_buy(self):
        assert classify_economy(credits=8000, spent=5000, round_num=10) == "full_buy"

    def test_eco_max_spend_is_800(self):
        assert ECONOMY_RULES["eco"]["max_spend"] == 800

    def test_full_buy_has_no_limit(self):
        assert ECONOMY_RULES["full_buy"]["max_spend"] == 99999


class TestUtilityRules:
    def test_flash_before_peek_is_skill(self):
        r = evaluate_utility_usage("peek", "flash_grenade", {})
        assert r is not None
        assert r["verdict"] == "SKILL"

    def test_flash_keyword_case_insensitive(self):
        r = evaluate_utility_usage("peek", "FLASH_ABILITY", {})
        assert r is not None
        assert r["verdict"] == "SKILL"

    def test_peek_no_utility_is_neutral(self):
        r = evaluate_utility_usage("peek", None, {})
        assert r is not None
        assert r["verdict"] == "NEUTRAL"

    def test_wasted_utility_is_mistake(self):
        r = evaluate_utility_usage("use_utility", "smoke", {"utility_impact": "none"})
        assert r is not None
        assert r["verdict"] == "MISTAKE"

    def test_non_peek_action_returns_none(self):
        r = evaluate_utility_usage("plant", None, {})
        assert r is None


class TestPositioningRules:
    def test_double_peek_uncoordinated_is_mistake(self):
        r = evaluate_positioning("peek", "attack", {"double_peek": True, "coordinated": False})
        assert r is not None
        assert r["verdict"] == "MISTAKE"

    def test_double_peek_coordinated_no_rule(self):
        r = evaluate_positioning("peek", "attack", {"double_peek": True, "coordinated": True})
        assert r is None  # coordenado não aciona a regra

    def test_crossfire_is_skill(self):
        r = evaluate_positioning("hold", "defense", {"crossfire": True})
        assert r is not None
        assert r["verdict"] == "SKILL"

    def test_defense_solo_aggressive_is_mistake(self):
        r = evaluate_positioning("aggressive_peek", "defense", {"teammates_nearby": 0})
        assert r is not None
        assert r["verdict"] == "MISTAKE"

    def test_defense_with_teammates_no_rule(self):
        r = evaluate_positioning("aggressive_peek", "defense", {"teammates_nearby": 2})
        assert r is None

    def test_attack_aggressive_no_rule(self):
        r = evaluate_positioning("aggressive_peek", "attack", {})
        assert r is None
