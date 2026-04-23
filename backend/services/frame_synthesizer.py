"""
Agrega múltiplos FrameAnalysis de um mesmo round em uma lista de Actions.

Lógica:
  - Agrupa frames consecutivos com o mesmo action_type → 1 Action
  - Usa o HP mais baixo visto no grupo (pior caso)
  - Usa utility_used_now do primeiro frame que a teve
  - Descarta grupos com < MIN_FRAMES_FOR_ACTION frames (noise)
"""
from typing import List, Optional
from models.action import Action, FrameAnalysis


MIN_FRAMES_FOR_ACTION = 1  # mínimo de frames para considerar uma ação


def synthesize_actions(
    frames: List[FrameAnalysis],
    round_num: int,
    side: str,
    economy: str,
    loadout_value: int,
    agent: str,
    weapon: str,
    frame_interval_sec: float = 2.0,
    analysis_start_sec: float = 0.0,
) -> List[Action]:
    """
    Transforma a lista de FrameAnalysis em Actions.
    Frames consecutivos com o mesmo action_type são fundidos.
    """
    if not frames:
        return []

    groups: List[List[FrameAnalysis]] = []
    current_group: List[FrameAnalysis] = [frames[0]]

    for frame in frames[1:]:
        if frame.action_type == current_group[-1].action_type:
            current_group.append(frame)
        else:
            groups.append(current_group)
            current_group = [frame]
    groups.append(current_group)

    actions: List[Action] = []

    for group_idx, group in enumerate(groups):
        if len(group) < MIN_FRAMES_FOR_ACTION:
            continue

        # Frame representativo: o do meio do grupo
        mid = group[len(group) // 2]

        # HP: mínimo visto (mais conservador)
        hp_values = [f.hp_visible for f in group if f.hp_visible is not None]
        hp = min(hp_values) if hp_values else 100

        # Utility: primeira que apareceu
        utility = next((f.utility_used_now for f in group if f.utility_used_now), None)

        # Detalhe descritivo do grupo
        action_detail = _describe_action(mid, group, weapon)

        # Timestamp no vídeo
        frame_index_in_round = sum(len(g) for g in groups[:group_idx])
        timestamp = analysis_start_sec + (frame_index_in_round * frame_interval_sec)

        action = Action(
            frame_index=frame_index_in_round,
            timestamp_seconds=round(timestamp, 1),
            agent=agent,
            hp_at_moment=hp,
            economy=economy,
            loadout_value=loadout_value,
            action_type=mid.action_type,
            action_detail=action_detail,
            utility_state=utility or "none",
            situation=mid.round_phase.value,
            side=side,
            round_num=round_num,
            frame_analysis=mid,
        )
        actions.append(action)

    return actions


def _describe_action(frame: FrameAnalysis, group: List[FrameAnalysis], weapon: str) -> str:
    pos = frame.player_position or "posição desconhecida"
    enemies = max(f.enemies_visible for f in group)
    duration = len(group)

    base = frame.action_detail or frame.action_type
    extras = []

    if enemies > 0:
        extras.append(f"{enemies} inimigo{'s' if enemies > 1 else ''} visível{'eis' if enemies > 1 else ''}")
    if frame.utility_used_now:
        extras.append(f"utility: {frame.utility_used_now}")
    if duration > 3:
        extras.append(f"{duration} frames")

    desc = f"{base} em {pos}"
    if extras:
        desc += f" ({', '.join(extras)})"
    return desc


def pick_key_actions(actions: List[Action], max_actions: int = 5) -> List[Action]:
    """
    Seleciona as ações mais relevantes para análise de veredito.
    Prioriza: peek/aggressive_peek > use_utility > outros.
    """
    priority = {
        "aggressive_peek": 10,
        "peek":            8,
        "plant":           9,
        "defuse":          9,
        "use_utility":     6,
        "rotate":          4,
        "hold":            2,
        "buy":             1,
        "idle":            0,
    }

    scored = sorted(
        actions,
        key=lambda a: priority.get(a.action_type, 0),
        reverse=True,
    )
    return scored[:max_actions]
