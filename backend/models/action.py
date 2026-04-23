from pydantic import BaseModel
from typing import Optional
from enum import Enum


class ActionType(str, Enum):
    HOLD = "hold"
    PEEK = "peek"
    ROTATE = "rotate"
    USE_UTILITY = "use_utility"
    BUY = "buy"
    IDLE = "idle"
    PLANT = "plant"
    DEFUSE = "defuse"
    AGGRESSIVE_PEEK = "aggressive_peek"


class RoundPhase(str, Enum):
    BUY = "buy"
    EARLY = "early"
    MID = "mid"
    LATE = "late"
    POST_PLANT = "post_plant"


class SpikeStatus(str, Enum):
    NONE = "none"
    CARRIED = "carried"
    PLANTED = "planted"
    DEFUSING = "defusing"


class FrameAnalysis(BaseModel):
    player_position: str
    action_type: str
    action_detail: str
    hp_visible: Optional[int] = None
    utility_used_now: Optional[str] = None
    enemies_visible: int = 0
    spike_status: SpikeStatus = SpikeStatus.NONE
    round_phase: RoundPhase = RoundPhase.MID


class Action(BaseModel):
    frame_index: int
    timestamp_seconds: float
    agent: str
    hp_at_moment: int
    economy: str
    loadout_value: int
    action_type: str
    action_detail: str
    utility_state: str
    situation: str
    side: str
    round_num: int
    frame_analysis: Optional[FrameAnalysis] = None
