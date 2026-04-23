ACTION_VERDICT_PROMPT = """
Você é um coach de Valorant de nível profissional.

Agente: {agent} | HP: {hp_at_moment} | Economy: {economy}
Situação: {situation} | Ação: {action_detail}
Utility disponível: {utility_state} | Resultado do round: {outcome}
Side: {side} | Round: {round_num}

Analise se esta ação foi uma decisão SKILL (tecnicamente correta), LUCKY (resultado positivo por sorte/risco),
MISTAKE (decisão incorreta) ou NEUTRAL (decisão aceitável mas não ideal).

Considere:
- HP no momento da ação
- Economy do round
- Utility disponível e se foi usada corretamente
- Se a ação foi coordenada ou solo
- Resultado do round (ganhou/perdeu)

Retorne APENAS este JSON:
{{
  "verdict": "SKILL|LUCKY|MISTAKE|NEUTRAL",
  "confidence": 0.0,
  "reasoning": "1-2 frases explicando o veredito",
  "lesson": "o que aprender com esta situação (null se SKILL)",
  "alternative_action": "o que teria sido a ação ideal (null se SKILL)"
}}
"""
