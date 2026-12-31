"""Post-processing: trim, concatenate, and finalize video segments."""

import shutil
import subprocess
import tempfile
from pathlib import Path

import structlog

from tech_demo.errors import RecordingError

logger = structlog.get_logger()


def concatenate_segments(segment_paths: list[str], output_path: str) -> None:
    """Concatenate multiple video segments into a single output file."""
    if not segment_paths:
        raise RecordingError("No segments to concatenate")

    if len(segment_paths) == 1:
        Path(segment_paths[0]).rename(output_path)
        return

    # Pass only generated names to the concat demuxer. User paths can contain
    # newlines and apostrophes, which otherwise become playlist instructions.
    with tempfile.TemporaryDirectory(dir=Path(output_path).resolve().parent) as d:
        folder = Path(d)
        entries = []
        for i, path in enumerate(segment_paths):
            source = Path(path).resolve(strict=True)
            if not source.is_file():
                raise RecordingError("Expected a regular segment file")
            segment = folder / f"part{i}.mp4"
            try:
                segment.hardlink_to(source)
            except OSError:
                shutil.copyfile(source, segment)
            entries.append(f"file {segment.name}\n")
        concat_file = folder / "segments.txt"
        concat_file.write_text("".join(entries))
        cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            str(concat_file),
            "-c",
            "copy",
            str(Path(output_path).resolve()),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
        if result.returncode != 0:
            raise RecordingError(
                f"Concatenation failed: {result.stderr}", returncode=result.returncode
            )
        logger.info("segments_concatenated", count=len(segment_paths), output=output_path)


def trim_video(input_path: str, output_path: str, start: float, duration: float) -> None:
    """Trim a video to a specific start time and duration."""
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        str(start),
        "-i",
        input_path,
        "-t",
        str(duration),
        "-c",
        "copy",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
    if result.returncode != 0:
        raise RecordingError(f"Trim failed: {result.stderr}", returncode=result.returncode)
