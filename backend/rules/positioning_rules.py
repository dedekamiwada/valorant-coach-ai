POSITIONING_RULES = {
    "double_peek_uncoordinated": {
        "verdict": "MISTAKE",
        "confidence": 0.80,
        "reasoning": "Double peek sem coordenação expõe dois jogadores ao mesmo ângulo simultaneamente.",
        "lesson": "Coordene peeks com o time via voz — peeks simultâneos devem ser jiggle+clear, não double exposure.",
        "alternative": "Peek em sequência: um atrai, o outro mata.",
    },
    "crossfire_position": {
        "verdict": "SKILL",
        "confidence": 0.85,
        "reasoning": "Posição de crossfire força o inimigo a escolher entre dois ângulos.",
        "lesson": None,
    },
    "off_angle": {
        "verdict": "NEUTRAL",
        "confidence": 0.40,
        "reasoning": "Off-angle surpreende mas pode ser situacional. IA avalia contexto.",
        "lesson": None,
    },
    "over_aggression": {
        "verdict": "MISTAKE",
        "confidence": 0.75,
        "reasoning": "Sair da posição segura sem informação aumenta risco desnecessariamente.",
        "lesson": "Em defense, mantenha posição e deixe o inimigo vir até você.",
        "alternative": "Hold a posição, use utility para colher informação.",
    },
    "retake_positioning": {
        "verdict": "SKILL",
        "confidence": 0.80,
        "reasoning": "Posicionamento correto para retake maximiza chances de defesa.",
        "lesson": None,
    },
}


def evaluate_positioning(action_type: str, side: str, context: dict) -> dict | None:
    if action_type == "aggressive_peek" and side == "defense":
        if context.get("teammates_nearby", 0) == 0:
            return POSITIONING_RULES["over_aggression"]
    if context.get("double_peek") and not context.get("coordinated"):
        return POSITIONING_RULES["double_peek_uncoordinated"]
    if context.get("crossfire"):
        return POSITIONING_RULES["crossfire_position"]
    return None
