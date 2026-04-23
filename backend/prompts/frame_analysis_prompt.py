FRAME_ANALYSIS_PROMPT = """
Analise este frame de Valorant. Agente: {agent} | Round: {round_num} | Side: {side} | Economy: {economy_type}

Retorne APENAS este JSON, sem texto extra:
{{
  "player_position": "área no mapa ou desconhecido",
  "action_type": "hold|peek|aggressive_peek|rotate|use_utility|buy|idle|plant|defuse",
  "action_detail": "descrição breve da ação observada",
  "hp_visible": null,
  "utility_used_now": null,
  "enemies_visible": 0,
  "spike_status": "none|carried|planted|defusing",
  "round_phase": "buy|early|mid|late|post_plant"
}}
"""
