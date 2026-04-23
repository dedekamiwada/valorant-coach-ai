HP_RULES = {
    "critical": {
        "threshold": 30,
        "label": "critical",
        "aggressive_peek_verdict": "MISTAKE",
        "confidence": 0.90,
        "lesson": "Com HP crítico (abaixo de 30), nunca faça peek agressivo. Reposicione ou aguarde suporte.",
    },
    "low": {
        "threshold": 50,
        "label": "low",
        "aggressive_peek_verdict": "MISTAKE",
        "confidence": 0.85,
        "lesson": "Com HP abaixo de 50, priorize reposicionar antes de re-engajar.",
    },
    "medium": {
        "threshold": 75,
        "label": "medium",
        "aggressive_peek_verdict": "NEUTRAL",
        "confidence": 0.60,
        "lesson": "Com HP médio, avalie se o peek vale o risco antes de executar.",
    },
    "full": {
        "threshold": 100,
        "label": "full",
        "aggressive_peek_verdict": "SKILL",
        "confidence": 0.70,
        "lesson": None,
    },
}


def get_hp_rule(hp: int) -> dict:
    if hp <= 30:
        return HP_RULES["critical"]
    elif hp <= 50:
        return HP_RULES["low"]
    elif hp <= 75:
        return HP_RULES["medium"]
    return HP_RULES["full"]
