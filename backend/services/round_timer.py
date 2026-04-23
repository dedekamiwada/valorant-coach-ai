"""
Estima os timestamps de início/fim de cada round a partir da duração total do vídeo.

Valorant timing (aproximado):
  - Buy phase   : 30s (rounds normais) / 45s (round 1 e 13)
  - Action phase: 80-100s
  - Intermission: ~30s (halftime)
  - Overtime    : rounds extras ~100s cada
"""
from dataclasses import dataclass
from typing import List


BUY_PHASE_NORMAL  = 30   # segundos
BUY_PHASE_PISTOL  = 45   # round 1 e 13
ACTION_PHASE      = 90   # ação + resolução
HALFTIME_PAUSE    = 30   # intervalo de meia
INTRO_OFFSET      = 10   # coisas antes do round 1 (loading, etc.)
ANALYSIS_START_OFFSET = 25  # começa a analisar após o buy phase


@dataclass
class RoundWindow:
    round_num: int
    start_sec: float    # início do round no vídeo
    end_sec: float      # fim do round no vídeo
    analysis_start: float  # início da análise (pós-buy phase)
    buy_phase_sec: int
    is_pistol: bool
    is_overtime: bool


def estimate_rounds(
    video_duration_sec: float,
    num_rounds: int,
    has_overtime: bool = False,
) -> List[RoundWindow]:
    """
    Divide o vídeo em janelas de round baseado na duração total.
    Usa timing médio do Valorant como âncora.
    """
    rounds: List[RoundWindow] = []
    cursor = float(INTRO_OFFSET)

    # Duração esperada sem OT
    regular_rounds = min(num_rounds, 24)
    ot_rounds = max(0, num_rounds - 24)

    # Estima duração total esperada (sem depender do vídeo)
    expected_normal = (
        (BUY_PHASE_PISTOL + ACTION_PHASE) * 2      # rounds 1 e 13
        + (BUY_PHASE_NORMAL + ACTION_PHASE) * (regular_rounds - 2)
        + HALFTIME_PAUSE
        + ot_rounds * (BUY_PHASE_NORMAL + ACTION_PHASE)
    )

    # Fator de correção: ajusta para o vídeo real
    useful_duration = video_duration_sec - INTRO_OFFSET
    correction = useful_duration / expected_normal if expected_normal > 0 else 1.0
    # Limita a correção a ±30% para evitar estimativas absurdas
    correction = max(0.7, min(1.3, correction))

    for i in range(1, num_rounds + 1):
        is_pistol = i in (1, 13)
        is_overtime = i > 24
        is_halftime = i == 13  # antes do round 13

        if is_halftime and i > 1:
            cursor += HALFTIME_PAUSE * correction

        buy = BUY_PHASE_PISTOL if is_pistol else BUY_PHASE_NORMAL
        action = ACTION_PHASE
        round_duration = (buy + action) * correction

        start = cursor
        end = cursor + round_duration
        analysis_start = start + (ANALYSIS_START_OFFSET * correction)

        rounds.append(RoundWindow(
            round_num=i,
            start_sec=round(start, 1),
            end_sec=round(end, 1),
            analysis_start=round(analysis_start, 1),
            buy_phase_sec=int(buy * correction),
            is_pistol=is_pistol,
            is_overtime=is_overtime,
        ))

        cursor = end

    return rounds


def clamp_to_video(windows: List[RoundWindow], video_duration: float) -> List[RoundWindow]:
    """Garante que nenhuma janela ultrapasse a duração real do vídeo."""
    clamped = []
    for w in windows:
        if w.start_sec >= video_duration:
            break
        end = min(w.end_sec, video_duration - 1)
        analysis_start = min(w.analysis_start, end - 5)
        clamped.append(RoundWindow(
            round_num=w.round_num,
            start_sec=w.start_sec,
            end_sec=end,
            analysis_start=analysis_start,
            buy_phase_sec=w.buy_phase_sec,
            is_pistol=w.is_pistol,
            is_overtime=w.is_overtime,
        ))
    return clamped
