from models.verdict import Verdict, VerdictType, VerdictSource
from rules.hp_thresholds import get_hp_rule
from rules.economy_rules import ECONOMY_RULES
from rules.utility_rules import evaluate_utility_usage
from rules.positioning_rules import evaluate_positioning
from prompts.action_verdict_prompt import ACTION_VERDICT_PROMPT


class VerdictEngine:
    def __init__(self, llm_client, confidence_threshold: float = 0.75):
        self.llm = llm_client
        self.confidence_threshold = confidence_threshold

    async def evaluate(self, action: dict, round_won: bool) -> Verdict:
        rule_result = self._apply_rules(action, round_won)

        if rule_result["confidence"] >= self.confidence_threshold:
            verdict_type = rule_result["verdict"]
            if verdict_type == "MISTAKE" and round_won:
                verdict_type = "LUCKY"

            return Verdict(
                verdict=VerdictType(verdict_type),
                confidence=rule_result["confidence"],
                reasoning=rule_result["reasoning"],
                source=VerdictSource.RULE_BASED,
                lesson=rule_result.get("lesson"),
                alternative_action=rule_result.get("alternative"),
            )

        return await self._ai_evaluate(action, round_won)

    def _apply_rules(self, action: dict, round_won: bool) -> dict:
        hp = action.get("hp_at_moment", 100)
        economy = action.get("economy", "full_buy")
        action_type = action.get("action_type", "")
        side = action.get("side", "attack")

        # Regra HP + peek agressivo
        if action_type in ("aggressive_peek", "peek"):
            hp_rule = get_hp_rule(hp)
            if hp_rule["confidence"] >= self.confidence_threshold:
                return {
                    "verdict": hp_rule["aggressive_peek_verdict"],
                    "confidence": hp_rule["confidence"],
                    "reasoning": (
                        f"Peek com {hp}HP é tecnicamente arriscado. "
                        + (
                            "Deu certo, mas tende a ser inconsistente a longo prazo."
                            if round_won
                            else "Resultou em desvantagem como esperado."
                        )
                    ),
                    "lesson": hp_rule.get("lesson"),
                    "alternative": "Recuar, recuperar posição segura, depois re-engajar.",
                }

        # Regra economia — gasto acima do permitido
        eco_rules = ECONOMY_RULES.get(economy, {})
        max_spend = eco_rules.get("max_spend", 99999)
        if action.get("loadout_value", 0) > max_spend:
            return {
                "verdict": "MISTAKE",
                "confidence": 0.80,
                "reasoning": f"Gasto acima do limite de {economy} prejudica o full buy futuro.",
                "lesson": eco_rules.get("lesson", "Respeite o limite de economia do round."),
                "alternative": "Classic + armor básico.",
            }

        # Regra utility
        utility_result = evaluate_utility_usage(
            action_type=action_type,
            utility_used=action.get("utility_state"),
            context=action,
        )
        if utility_result and utility_result["confidence"] >= self.confidence_threshold:
            return {
                "verdict": utility_result["verdict"],
                "confidence": utility_result["confidence"],
                "reasoning": utility_result["reasoning"],
                "lesson": utility_result.get("lesson"),
                "alternative": None,
            }

        # Regra posicionamento
        position_result = evaluate_positioning(
            action_type=action_type,
            side=side,
            context=action,
        )
        if position_result and position_result["confidence"] >= self.confidence_threshold:
            return {
                "verdict": position_result["verdict"],
                "confidence": position_result["confidence"],
                "reasoning": position_result["reasoning"],
                "lesson": position_result.get("lesson"),
                "alternative": position_result.get("alternative"),
            }

        return {"verdict": "INCONCLUSIVO", "confidence": 0.0, "reasoning": ""}

    async def _ai_evaluate(self, action: dict, round_won: bool) -> Verdict:
        prompt = ACTION_VERDICT_PROMPT.format(
            **action,
            outcome="ganhou" if round_won else "perdeu",
        )
        result = await self.llm.get_verdict(prompt)
        return Verdict(
            verdict=VerdictType(result["verdict"]),
            confidence=result.get("confidence", 0.7),
            reasoning=result.get("reasoning", ""),
            source=VerdictSource.AI_EVALUATED,
            lesson=result.get("lesson"),
            alternative_action=result.get("alternative_action"),
        )
