"""Detector de trechos de gameplay de Valorant em VODs longos (ex.: YouTube).

Objetivo
--------
VODs de pros no YouTube costumam ter intro, ads de mentoria, highlights de
outros jogadores, "talking head" do dono do canal, replays, etc. O pipeline
atual (``round_timer.estimate_rounds``) assume que o vídeo é uma partida limpa
e divide a duração total por número estimado de rounds — o que desalinha tudo
quando há qualquer interrupção.

Este módulo substitui essa estimativa por uma **detecção visual**:

1. Amostra 1 frame a cada ``sampling_interval_sec`` segundos do VOD inteiro via
   ffmpeg (barato: ~720 frames para um VOD de 60min com intervalo 5s).
2. Classifica cada frame com a mesma llava (via Ollama) em 4 estados:

   - ``action``       — round em andamento (HUD de Valorant + jogo rolando)
   - ``buy``          — tela de buy phase (início de round, HP=100, timer buy)
   - ``round_end``    — fim de round (tela VICTORY/DEFEAT, scoreboard)
   - ``non_gameplay`` — ad, talking head, menu, loading, replay de outro match,
     highlight de outro pro, tudo que NÃO é Valorant gameplay da VOD atual

3. Agrupa frames consecutivos do mesmo estado e deriva ``RoundWindow``s a partir
   das transições (``buy`` seguido de ``action`` = começo de round; ``action``
   seguido de ``round_end``/``non_gameplay``/``buy`` = fim do round anterior).

Segmentos ``non_gameplay`` são descartados — eles não viram rounds e seus
frames não entram na síntese de ações.

Caso a detecção falhe (Ollama indisponível, VOD corrompido, etc.), o chamador
deve fazer fallback para ``round_timer.estimate_rounds`` — por isso o detector
pode levantar ``GameplayDetectionFailed``.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Literal, Optional

import ffmpeg
import ollama

from services.round_timer import RoundWindow


logger = logging.getLogger(__name__)


FrameState = Literal["action", "buy", "round_end", "non_gameplay"]


GAMEPLAY_CLASSIFICATION_PROMPT = """Você está classificando um único frame de vídeo para decidir se ele pertence a uma partida de Valorant em andamento.

Responda **APENAS** com um objeto JSON no formato exato:

{"state": "action|buy|round_end|non_gameplay", "reason": "breve justificativa"}

Como decidir o `state`:

- `action`: jogo de Valorant em andamento, com HUD completo (crosshair no centro, HP/escudo no canto inferior, ícones de habilidades, minimapa, timer de round rolando, spike/plant status). O jogador está se movimentando ou mirando.
- `buy`: tela de **buy phase** do Valorant — timer de "Buy Phase" visível, menu de compra ou jogadores andando pelo spawn, HP=100, loadout sendo escolhido. Início de round.
- `round_end`: tela de fim de round — banner "VICTORY" ou "DEFEAT" ou "ROUND X" de transição, placar mostrando score após o ponto. Não é gameplay ativo.
- `non_gameplay`: qualquer outra coisa — tela de menu principal, loading, replay de outro jogador, highlight de outra partida, propaganda de mentoria/curso/boost, dono do canal falando para a câmera, intro/outro do vídeo, tela preta, editor de imagem, overlay grande cobrindo o jogo, YouTube end screen.

Importante: se o frame mostra algum jogo que NÃO é Valorant, ou mostra Valorant mas é claramente um clipe inserido pelo editor (ex.: replay antigo, highlight de outro pro), classifique como `non_gameplay`. Só marque `action`/`buy`/`round_end` quando for **a partida atual** do vídeo.

Frame:"""


class GameplayDetectionFailed(RuntimeError):
    """Levantada quando a detecção falha de forma irrecuperável (ex.: nenhum
    frame amostrado pôde ser classificado). O chamador deve fazer fallback."""


@dataclass
class FrameSample:
    """Um frame amostrado do VOD com seu timestamp aproximado."""

    timestamp_sec: float
    path: str
    state: Optional[FrameState] = None


@dataclass
class GameplaySegment:
    """Um trecho contínuo de gameplay identificado no VOD."""

    start_sec: float
    end_sec: float
    # Cada sub-round detectado dentro do segmento: (round_start, round_end).
    # Usa as transições de ``buy`` → ``action`` para marcar início de round.
    round_boundaries: List[tuple[float, float]]


def sample_frames(
    video_path: str,
    output_dir: str,
    sampling_interval_sec: int = 5,
    video_duration_sec: Optional[float] = None,
) -> List[FrameSample]:
    """Amostra 1 frame a cada ``sampling_interval_sec`` segundos do VOD.

    Mais barato que ``FrameExtractor.extract_frames`` porque não tem limite
    ``max_frames_per_round`` e não precisa de janela de round específica.
    """
    os.makedirs(output_dir, exist_ok=True)
    output_pattern = os.path.join(output_dir, "sample_%05d.jpg")

    (
        ffmpeg.input(video_path)
        .filter("fps", fps=f"1/{sampling_interval_sec}")
        .output(output_pattern, q=4)
        .overwrite_output()
        .run(quiet=True)
    )

    paths = sorted(
        str(p) for p in Path(output_dir).iterdir() if p.suffix == ".jpg"
    )
    samples: List[FrameSample] = []
    for idx, path in enumerate(paths):
        # Aproximação: o frame N corresponde a N*sampling_interval_sec
        # segundos no vídeo original. Aceitável para sampling grosso.
        ts = idx * sampling_interval_sec
        if video_duration_sec is not None and ts > video_duration_sec:
            break
        samples.append(FrameSample(timestamp_sec=ts, path=path))
    return samples


class GameplayDetector:
    """Classifica frames amostrados como gameplay/não-gameplay e agrupa rounds.

    Reusa ``ollama.Client`` direto (mesma abordagem do ``VisionAnalyzer``) para
    não acoplar o detector à assinatura de ``analyze_frame``, que retorna um
    schema bem maior do que precisamos aqui.
    """

    def __init__(
        self,
        host: str = "http://localhost:11434",
        model: str = "llava",
        sampling_interval_sec: int = 5,
    ):
        self.client = ollama.Client(host=host)
        self.model = model
        self.sampling_interval_sec = sampling_interval_sec

    def _classify_frame(self, image_path: str) -> FrameState:
        with open(image_path, "rb") as f:
            image_b64 = base64.b64encode(f.read()).decode("utf-8")

        response = self.client.chat(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": GAMEPLAY_CLASSIFICATION_PROMPT,
                    "images": [image_b64],
                }
            ],
        )
        raw = response.message.content or ""

        clean = re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip()
        match = re.search(r"\{.*\}", clean, re.DOTALL)
        if not match:
            logger.warning(
                "Gameplay classifier: unparseable response for %s — defaulting to non_gameplay. Raw: %s",
                image_path,
                raw[:200],
            )
            return "non_gameplay"

        try:
            data = json.loads(match.group())
        except json.JSONDecodeError:
            logger.warning(
                "Gameplay classifier: invalid JSON for %s — defaulting to non_gameplay. Raw: %s",
                image_path,
                raw[:200],
            )
            return "non_gameplay"

        state = (data.get("state") or "").lower().strip()
        if state not in ("action", "buy", "round_end", "non_gameplay"):
            return "non_gameplay"
        return state  # type: ignore[return-value]

    def classify_samples(self, samples: List[FrameSample]) -> List[FrameSample]:
        """Classifica cada amostra. Erros em frames individuais são logados e
        o frame marcado como ``non_gameplay`` (fail-safe: prefere descartar)."""
        for s in samples:
            try:
                s.state = self._classify_frame(s.path)
            except Exception as exc:
                logger.warning(
                    "Gameplay classifier failed on %s: %s — marking non_gameplay",
                    s.path,
                    exc,
                )
                s.state = "non_gameplay"
        return samples

    @staticmethod
    def group_into_rounds(
        samples: List[FrameSample],
        min_action_frames_per_round: int = 2,
    ) -> List[GameplaySegment]:
        """Converte a sequência classificada em segmentos de gameplay + rounds.

        Regra de rounds:

        - Um round começa no primeiro frame ``buy`` após ``non_gameplay`` /
          ``round_end`` / início, OU no primeiro ``action`` se não houve ``buy``
          antes (caso o sampling tenha pulado o buy phase).
        - Um round termina quando aparece ``round_end`` ou ``non_gameplay``
          após uma sequência de ``action`` com pelo menos
          ``min_action_frames_per_round`` frames.
        - Segmentos ``non_gameplay`` não viram rounds.
        """
        segments: List[GameplaySegment] = []
        current_segment_start: Optional[float] = None
        current_segment_boundaries: List[tuple[float, float]] = []
        current_round_start: Optional[float] = None
        action_count_in_round = 0

        def close_round(end_ts: float):
            nonlocal current_round_start, action_count_in_round
            if (
                current_round_start is not None
                and action_count_in_round >= min_action_frames_per_round
            ):
                current_segment_boundaries.append(
                    (current_round_start, end_ts)
                )
            current_round_start = None
            action_count_in_round = 0

        def close_segment(end_ts: float):
            nonlocal current_segment_start, current_segment_boundaries
            close_round(end_ts)
            if (
                current_segment_start is not None
                and current_segment_boundaries
            ):
                segments.append(
                    GameplaySegment(
                        start_sec=current_segment_start,
                        end_sec=end_ts,
                        round_boundaries=current_segment_boundaries,
                    )
                )
            current_segment_start = None
            current_segment_boundaries = []

        for s in samples:
            state = s.state or "non_gameplay"
            ts = s.timestamp_sec

            if state == "non_gameplay":
                close_segment(ts)
                continue

            if current_segment_start is None:
                current_segment_start = ts

            if state == "buy":
                # Fecha round anterior (se houver) e começa novo
                close_round(ts)
                current_round_start = ts
            elif state == "action":
                if current_round_start is None:
                    # Não tivemos buy detectado — round começa aqui mesmo
                    current_round_start = ts
                action_count_in_round += 1
            elif state == "round_end":
                close_round(ts)

        # Fecha o último segmento assumindo que vai até o último sample
        if samples:
            last_ts = samples[-1].timestamp_sec
            close_segment(last_ts)

        return segments

    def detect(
        self,
        video_path: str,
        output_dir: str,
        video_duration_sec: Optional[float] = None,
    ) -> List[GameplaySegment]:
        """Pipeline completo: amostra + classifica + agrupa.

        Levanta ``GameplayDetectionFailed`` se não conseguir amostrar nenhum
        frame (ffmpeg falhou) ou se 100% dos frames ficaram ``non_gameplay``
        (o VOD pode não ser Valorant ou o classificador pode ter quebrado)."""
        samples = sample_frames(
            video_path,
            output_dir,
            sampling_interval_sec=self.sampling_interval_sec,
            video_duration_sec=video_duration_sec,
        )
        if not samples:
            raise GameplayDetectionFailed(
                "Nenhum frame amostrado do VOD — verifique o arquivo e o ffmpeg."
            )

        samples = self.classify_samples(samples)

        gameplay_count = sum(
            1 for s in samples if s.state and s.state != "non_gameplay"
        )
        if gameplay_count == 0:
            raise GameplayDetectionFailed(
                f"Nenhum frame classificado como gameplay entre {len(samples)} amostras. "
                "VOD pode não ser Valorant ou o classificador falhou."
            )

        return self.group_into_rounds(samples)


def segments_to_round_windows(
    segments: List[GameplaySegment],
    analysis_start_offset: float = 15.0,
) -> List[RoundWindow]:
    """Achata a lista aninhada de segmentos → rounds em ``RoundWindow``s.

    ``analysis_start_offset`` é subtraído da janela de análise (pula o buy
    phase dentro do round, que não tem gameplay mecânica útil).
    """
    windows: List[RoundWindow] = []
    round_num = 0
    for seg in segments:
        for start_sec, end_sec in seg.round_boundaries:
            round_num += 1
            is_pistol = round_num in (1, 13)
            analysis_start = min(start_sec + analysis_start_offset, end_sec - 5)
            windows.append(
                RoundWindow(
                    round_num=round_num,
                    start_sec=round(start_sec, 1),
                    end_sec=round(end_sec, 1),
                    analysis_start=round(max(analysis_start, start_sec), 1),
                    buy_phase_sec=int(min(analysis_start_offset, end_sec - start_sec)),
                    is_pistol=is_pistol,
                    is_overtime=round_num > 24,
                )
            )
    return windows
