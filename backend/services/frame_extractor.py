import ffmpeg
import os
from pathlib import Path
from typing import List


class FrameExtractor:
    def __init__(self, interval_seconds: int = 2, max_frames_per_round: int = 60):
        self.interval_seconds = interval_seconds
        self.max_frames_per_round = max_frames_per_round

    def extract_frames(self, video_path: str, output_dir: str, round_start: float = 0, round_end: float | None = None) -> List[str]:
        os.makedirs(output_dir, exist_ok=True)
        output_pattern = os.path.join(output_dir, "frame_%04d.jpg")

        stream = ffmpeg.input(video_path, ss=round_start)

        if round_end is not None:
            duration = round_end - round_start
            stream = ffmpeg.input(video_path, ss=round_start, t=duration)

        (
            stream
            .filter("fps", fps=f"1/{self.interval_seconds}")
            .output(output_pattern, vframes=self.max_frames_per_round, q=2)
            .overwrite_output()
            .run(quiet=True)
        )

        frames = sorted(
            [os.path.join(output_dir, f) for f in os.listdir(output_dir) if f.endswith(".jpg")]
        )
        return frames

    def get_video_duration(self, video_path: str) -> float:
        probe = ffmpeg.probe(video_path)
        duration = float(probe["format"]["duration"])
        return duration

    def validate_video(self, video_path: str, min_resolution: int = 1080) -> bool:
        try:
            probe = ffmpeg.probe(video_path)
            video_stream = next(
                (s for s in probe["streams"] if s["codec_type"] == "video"), None
            )
            if not video_stream:
                return False
            height = int(video_stream.get("height", 0))
            return height >= min_resolution
        except ffmpeg.Error:
            return False
