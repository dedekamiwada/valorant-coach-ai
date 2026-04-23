from enum import Enum
from pydantic import BaseModel
from typing import Optional


class VerdictType(str, Enum):
    SKILL = "SKILL"
    LUCKY = "LUCKY"
    MISTAKE = "MISTAKE"
    NEUTRAL = "NEUTRAL"


class VerdictSource(str, Enum):
    RULE_BASED = "RULE_BASED"
    AI_EVALUATED = "AI_EVALUATED"


class Verdict(BaseModel):
    verdict: VerdictType
    confidence: float
    reasoning: str
    source: VerdictSource
    lesson: Optional[str] = None
    alternative_action: Optional[str] = None
