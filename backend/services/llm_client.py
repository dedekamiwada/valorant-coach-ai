from groq import Groq
import json
import re


class LLMClient:
    def __init__(self, api_key: str, model: str = "llama-3.1-70b-versatile"):
        self.client = Groq(api_key=api_key)
        self.model = model

    async def get_verdict(self, prompt: str) -> dict:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": "Você é um coach de Valorant de nível mundial. Responda APENAS em JSON válido, sem texto extra.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1000,
        )
        raw = response.choices[0].message.content
        return self._safe_parse(raw)

    async def generate_report(self, prompt: str) -> dict:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": "Você é um coach de Valorant de nível mundial. Responda em JSON válido.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.5,
            max_tokens=3000,
        )
        raw = response.choices[0].message.content
        return self._safe_parse(raw)

    def _safe_parse(self, raw: str) -> dict:
        clean = re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip()
        try:
            return json.loads(clean)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", clean, re.DOTALL)
            if match:
                return json.loads(match.group())
            raise ValueError(f"Resposta não é JSON válido: {raw[:300]}")
