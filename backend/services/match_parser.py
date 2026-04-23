"""
Parseia a resposta da Henrik Dev API em estruturas internas do projeto.
Extrai por round: economy, resultado, side, stats do jogador.
"""
from dataclasses import dataclass, field
from typing import List, Optional
from rules.economy_rules import classify_economy


@dataclass
class RoundMeta:
    round_num: int          # 1-based
    side: str               # "attack" | "defense"
    economy_type: str       # "eco" | "force_buy" | "half_buy" | "full_buy" | "pistol"
    round_won: bool
    win_condition: str      # "Elimination" | "Defuse" | "Detonate" | "Time"
    loadout_value: int
    remaining_credits: int
    spent_credits: int
    weapon_name: str
    armor_name: str
    kills: int
    deaths: int
    assists: int
    damage_dealt: int


@dataclass
class MatchMeta:
    match_id: str
    map_name: str
    game_mode: str
    start_time_millis: int
    rounds: List[RoundMeta] = field(default_factory=list)
    player_team: str = ""
    final_score: str = ""


def parse_match(api_response: dict, player_puuid: str) -> MatchMeta:
    data = api_response.get("data", {})
    metadata = data.get("metadata", {})
    players = data.get("players", {})
    rounds_data = data.get("rounds", [])
    teams = data.get("teams", {})

    # Determina o time do jogador
    player_info = _find_player(players, player_puuid)
    player_team = player_info.get("team", "Red").lower()  # "red" | "blue"

    # Score final
    red_score  = teams.get("red",  {}).get("rounds_won", 0)
    blue_score = teams.get("blue", {}).get("rounds_won", 0)
    final_score = f"{red_score}:{blue_score}"

    match = MatchMeta(
        match_id=metadata.get("matchid", ""),
        map_name=metadata.get("map", {}).get("name", "unknown") if isinstance(metadata.get("map"), dict) else metadata.get("map", "unknown"),
        game_mode=metadata.get("mode", "Competitive"),
        start_time_millis=metadata.get("started_at", 0),
        player_team=player_team,
        final_score=final_score,
    )

    for i, round_data in enumerate(rounds_data):
        round_num = i + 1
        round_meta = _parse_round(round_data, round_num, player_puuid, player_team)
        match.rounds.append(round_meta)

    return match


def _find_player(players: dict, puuid: str) -> dict:
    all_players = players.get("all_players", [])
    for p in all_players:
        if p.get("puuid") == puuid:
            return p
    return {}


def _parse_round(round_data: dict, round_num: int, player_puuid: str, player_team: str) -> RoundMeta:
    # Determina side do jogador neste round
    # Rounds 1-12: Red = attack, Blue = defense; depois inverte
    if round_num <= 12:
        side = "attack" if player_team == "red" else "defense"
    elif round_num <= 24:
        side = "defense" if player_team == "red" else "attack"
    else:
        # Overtime alterna a cada round
        ot_round = round_num - 24
        if ot_round % 2 == 1:
            side = "attack" if player_team == "red" else "defense"
        else:
            side = "defense" if player_team == "red" else "attack"

    # Resultado do round para o jogador
    winning_team = round_data.get("winning_team", "").lower()
    round_won = winning_team == player_team

    win_condition = round_data.get("end_type", "Elimination")

    # Stats do jogador neste round
    player_stats = _find_player_stats(round_data, player_puuid)
    economy = player_stats.get("economy", {})

    loadout_value = economy.get("loadout_value", 0)
    remaining    = economy.get("remaining", 0)
    spent        = economy.get("spent", 0)

    weapon = economy.get("weapon") or {}
    armor  = economy.get("armor")  or {}
    weapon_name = weapon.get("name", "Classic") if isinstance(weapon, dict) else str(weapon)
    armor_name  = armor.get("name",  "none")    if isinstance(armor,  dict) else str(armor)

    kill_events = round_data.get("player_stats", [])
    kills   = player_stats.get("kills", 0)
    deaths  = 0  # Henrik v3 não expõe mortes por round diretamente
    assists = player_stats.get("assists", 0)
    damage  = sum(
        d.get("damage", 0)
        for d in player_stats.get("damage", [])
    )

    economy_type = classify_economy(
        credits=remaining + spent,
        spent=spent,
        round_num=round_num,
    )

    return RoundMeta(
        round_num=round_num,
        side=side,
        economy_type=economy_type,
        round_won=round_won,
        win_condition=win_condition,
        loadout_value=loadout_value,
        remaining_credits=remaining,
        spent_credits=spent,
        weapon_name=weapon_name,
        armor_name=armor_name,
        kills=kills,
        deaths=deaths,
        assists=assists,
        damage_dealt=damage,
    )


def _find_player_stats(round_data: dict, puuid: str) -> dict:
    for ps in round_data.get("player_stats", []):
        if ps.get("player_puuid") == puuid:
            return ps
    return {}


def get_player_puuid(api_response: dict, name: str, tag: str) -> str:
    """Extrai o PUUID do jogador a partir do nome#tag."""
    players = api_response.get("data", {}).get("players", {}).get("all_players", [])
    name_lower = name.lower()
    tag_lower  = tag.lower()
    for p in players:
        if (p.get("name", "").lower() == name_lower
                and p.get("tag", "").lower() == tag_lower):
            return p.get("puuid", "")
    return ""
