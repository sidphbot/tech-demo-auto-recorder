"""Post-processing: trim, concatenate, and finalize video segments."""

import subprocess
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

    # Create ffmpeg concat file list
    concat_file = Path(output_path).parent / ".concat_list.txt"
    try:
        concat_file.write_text(
            "\n".join(f"file '{p}'" for p in segment_paths)
        )

        cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c",
            "copy",
            output_path,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise RecordingError(
                f"Concatenation failed: {result.stderr}", returncode=result.returncode
            )
        logger.info("segments_concatenated", count=len(segment_paths), output=output_path)
    finally:
        concat_file.unlink(missing_ok=True)


def trim_video(
    input_path: str, output_path: str, start: float, duration: float
) -> None:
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
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RecordingError(
            f"Trim failed: {result.stderr}", returncode=result.returncode
        )
