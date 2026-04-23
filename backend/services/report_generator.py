import json
from models.round import MatchAnalysis
from models.verdict import VerdictType
from prompts.report_prompt import REPORT_PROMPT


class ReportGenerator:
    def __init__(self, llm_client, knowledge_base=None):
        self.llm = llm_client
        self.kb = knowledge_base

    async def generate(self, match: MatchAnalysis) -> dict:
        match_summary = self._summarize_match(match)

        # Pro comparison é opcional — falha silenciosa se Ollama/ChromaDB indisponível
        pro_comparison = {"pro_name": "N/A", "message": "Knowledge base não disponível."}
        try:
            if self.kb is not None:
                pro_comparison = await self._find_pro_comparison(match)
        except Exception as e:
            pro_comparison = {"pro_name": "N/A", "message": f"Comparação com pro indisponível: {e}"}

        pro_name = pro_comparison.get("pro_name", "jogador profissional")
        prompt = REPORT_PROMPT.format(
            match_summary_json=json.dumps(match_summary, ensure_ascii=False, indent=2),
            pro_name=pro_name,
            pro_comparison_json=json.dumps(pro_comparison, ensure_ascii=False, indent=2),
        )

        report = await self.llm.generate_report(prompt)
        report["match_id"] = match.match_id
        report["player_name"] = match.player_name
        report["agent"] = match.agent
        report["map"] = match.map_name
        report["rounds_analyzed"] = len(match.rounds)
        report["pro_comparison"] = pro_comparison
        return report

    def _summarize_match(self, match: MatchAnalysis) -> dict:
        all_verdicts = []
        for round_data in match.rounds:
            all_verdicts.extend(round_data.verdicts)

        verdict_counts = {v.value: 0 for v in VerdictType}
        for v in all_verdicts:
            verdict_counts[v.verdict.value] += 1

        rounds_won = sum(1 for r in match.rounds if r.round_won)
        economy_mistakes = [
            v for v in all_verdicts
            if v.verdict == VerdictType.MISTAKE and v.lesson and "eco" in v.lesson.lower()
        ]

        return {
            "player": match.player_name or "Jogador",
            "agent": match.agent,
            "map": match.map_name,
            "rounds_won": rounds_won,
            "rounds_total": len(match.rounds),
            "verdict_distribution": verdict_counts,
            "total_actions_analyzed": len(all_verdicts),
            "economy_mistake_count": len(economy_mistakes),
            "top_mistakes": [
                {"reasoning": v.reasoning, "lesson": v.lesson}
                for v in all_verdicts
                if v.verdict == VerdictType.MISTAKE
            ][:5],
            "top_skills": [
                {"reasoning": v.reasoning}
                for v in all_verdicts
                if v.verdict == VerdictType.SKILL
            ][:5],
        }

    async def _find_pro_comparison(self, match: MatchAnalysis) -> dict:
        if self.kb.count() == 0:
            return {"pro_name": "N/A", "message": "Knowledge base vazia — use /pro para adicionar análises de pros."}

        most_common_situation = self._get_most_common_situation(match)
        similar = self.kb.find_similar(
            agent=match.agent,
            side="attack",
            situation=most_common_situation,
            action="peek",
            n_results=1,
        )

        if not similar:
            return {"pro_name": "N/A", "message": "Nenhum pro encontrado para este agente na knowledge base."}

        best = similar[0]
        return {
            "pro_name": best["metadata"].get("pro", "Pro"),
            "situation": best["metadata"].get("situation"),
            "pro_action": best["document"],
            "lesson": best["metadata"].get("lesson"),
            "similarity_score": round(best["similarity"], 2),
        }

    def _get_most_common_situation(self, match: MatchAnalysis) -> str:
        situations = [a.situation for r in match.rounds for a in r.actions]
        if not situations:
            return "mid"
        return max(set(situations), key=situations.count)
