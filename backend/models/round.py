from pydantic import BaseModel
from typing import Optional, List
from .action import Action
from .verdict import Verdict


class RoundAnalysis(BaseModel):
    round_num: int
    side: str  # "attack" | "defense"
    economy_type: str  # "full_buy" | "eco" | "force_buy" | "half_buy"
    round_won: bool
    actions: List[Action] = []
    verdicts: List[Verdict] = []
    round_summary: Optional[str] = None


class MatchAnalysis(BaseModel):
    match_id: str
    player_name: str
    agent: str
    map_name: str
    rounds: List[RoundAnalysis] = []
    overall_score: Optional[float] = None
    analysis_status: str = "pending"  # pending | processing | completed | failed
