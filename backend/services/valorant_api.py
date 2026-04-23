import httpx
from typing import Optional


class ValorantAPI:
    def __init__(self, api_key: str, base_url: str = "https://api.henrikdev.xyz/valorant"):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {"Authorization": api_key}

    async def get_match(self, match_id: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.base_url}/v2/match/{match_id}",
                headers=self.headers,
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json()

    async def get_player_matches(self, region: str, name: str, tag: str, count: int = 5) -> list:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.base_url}/v3/matches/{region}/{name}/{tag}",
                params={"size": count},
                headers=self.headers,
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json().get("data", [])

    async def get_account(self, name: str, tag: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.base_url}/v1/account/{name}/{tag}",
                headers=self.headers,
                timeout=30,
            )
            resp.raise_for_status()
            return resp.json().get("data", {})

    def parse_round_economy(self, round_data: dict, player_puuid: str) -> dict:
        player_stats = next(
            (p for p in round_data.get("player_stats", []) if p["player_puuid"] == player_puuid),
            {},
        )
        economy = player_stats.get("economy", {})
        return {
            "loadout_value": economy.get("loadout_value", 0),
            "remaining_credits": economy.get("remaining", 0),
            "spent_credits": economy.get("spent", 0),
            "armor": economy.get("armor", {}).get("name", "none"),
            "weapon": economy.get("weapon", {}).get("name", "unknown"),
        }
