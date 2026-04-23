UTILITY_RULES = {
    "flash_before_peek": {
        "verdict": "SKILL",
        "confidence": 0.80,
        "reasoning": "Usar flash antes do peek é mecanicamente correto e maximiza vantagem de informação.",
        "lesson": None,
    },
    "peek_without_utility": {
        "verdict": "NEUTRAL",
        "confidence": 0.55,
        "reasoning": "Peek sem utility pode ser aceitável dependendo do contexto.",
        "lesson": "Considere usar utility antes de peeks expostos.",
    },
    "utility_wasted": {
        "verdict": "MISTAKE",
        "confidence": 0.75,
        "reasoning": "Utility usada sem impacto tático é um desperdício.",
        "lesson": "Use utility em momentos de pressão ou para criar vantagem de números.",
    },
    "utility_saved_on_eco_lost": {
        "verdict": "MISTAKE",
        "confidence": 0.70,
        "reasoning": "Guardar utility em eco que foi perdido desperdiça recursos.",
        "lesson": "Em eco, use tudo que tiver — o round está perdido de qualquer forma.",
    },
    "molly_on_plant": {
        "verdict": "SKILL",
        "confidence": 0.85,
        "reasoning": "Molly na spike durante post-plant é timing correto e maximiza pressão.",
        "lesson": None,
    },
}


def evaluate_utility_usage(action_type: str, utility_used: str | None, context: dict) -> dict | None:
    if action_type == "peek" and utility_used and "flash" in utility_used.lower():
        return UTILITY_RULES["flash_before_peek"]
    if action_type == "peek" and not utility_used:
        return UTILITY_RULES["peek_without_utility"]
    if action_type == "use_utility" and context.get("utility_impact") == "none":
        return UTILITY_RULES["utility_wasted"]
    return None
