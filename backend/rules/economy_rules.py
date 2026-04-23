ECONOMY_RULES = {
    "eco": {
        "max_spend": 800,
        "recommended_guns": ["Classic", "Sheriff"],
        "armor": False,
        "label": "Eco",
        "lesson": "Em eco, gaste apenas o mínimo para preservar bank. Mire no full buy do próximo round.",
    },
    "force_buy": {
        "max_spend": 2500,
        "recommended_guns": ["Spectre", "Ghost", "Stinger"],
        "armor": True,
        "label": "Force Buy",
        "lesson": "Force buy é uma aposta. Priorize utility sobre armas caras.",
    },
    "half_buy": {
        "max_spend": 3000,
        "recommended_guns": ["Spectre", "Bulldog", "Marshal"],
        "armor": True,
        "label": "Half Buy",
        "lesson": "Half buy deve equilibrar arma decente + utility básica.",
    },
    "full_buy": {
        "max_spend": 99999,
        "recommended_guns": ["Vandal", "Phantom", "Operator"],
        "armor": True,
        "label": "Full Buy",
        "lesson": None,
    },
    "pistol": {
        "max_spend": 900,
        "recommended_guns": ["Classic", "Ghost", "Sheriff"],
        "armor": False,
        "label": "Pistol Round",
        "lesson": "No pistol round, economy compartilhada. Coordene compras com o time.",
    },
}


def classify_economy(credits: int, spent: int, round_num: int) -> str:
    if round_num in (1, 13):
        return "pistol"
    if spent <= 800:
        return "eco"
    if spent <= 2500:
        return "force_buy"
    if spent <= 3800:
        return "half_buy"
    return "full_buy"
