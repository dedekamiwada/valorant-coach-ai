import ollama
import base64
import json
import re
from pathlib import Path

from models.action import FrameAnalysis
from prompts.frame_analysis_prompt import FRAME_ANALYSIS_PROMPT


class VisionAnalyzer:
    def __init__(self, host: str = "http://localhost:11434", model: str = "llava"):
        self.model = model
        self.client = ollama.Client(host=host)

    def _encode_image(self, image_path: str) -> str:
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    async def analyze_frame(self, image_path: str, context: dict) -> FrameAnalysis:
        image_b64 = self._encode_image(image_path)
        prompt = FRAME_ANALYSIS_PROMPT.format(
            agent=context["agent"],
            round_num=context["round_num"],
            side=context["side"],
            economy_type=context["economy_type"],
        )
        response = self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                    "images": [image_b64],
                }
            ],
        )
        raw = response.message.content
        return self._parse_response(raw)

    def _parse_response(self, raw: str) -> FrameAnalysis:
        clean = re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip()
        match = re.search(r"\{.*\}", clean, re.DOTALL)
        if match:
            data = json.loads(match.group())
            data.setdefault("hp_visible", None)
            data.setdefault("utility_used_now", None)
            data.setdefault("enemies_visible", 0)
            return FrameAnalysis(**data)
        raise ValueError(f"Resposta inválida do modelo de visão: {raw[:200]}")
