"""ffmpeg-based screen recorder."""

import signal
import subprocess

import structlog

from tech_demo.errors import RecordingError

logger = structlog.get_logger()


class Recorder:
    """Manages an ffmpeg x11grab recording subprocess."""

    def __init__(
        self,
        display: str = ":0",
        resolution: str = "1920x1080",
        framerate: int = 30,
        output_path: str = "output/demo.mp4",
    ):
        self.display = display
        self.resolution = resolution
        self.framerate = framerate
        self.output_path = output_path
        self._process: subprocess.Popen | None = None
        self._paused: bool = False

    @property
    def is_recording(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(self) -> None:
        if self.is_recording:
            raise RecordingError("Recording already in progress")

        cmd = [
            "ffmpeg",
            "-y",
            "-video_size",
            self.resolution,
            "-framerate",
            str(self.framerate),
            "-f",
            "x11grab",
            "-i",
            self.display,
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            self.output_path,
        ]

        logger.info("recorder_start", output=self.output_path)
        try:
            self._process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
        except FileNotFoundError:
            raise RecordingError("ffmpeg not found. Install ffmpeg to record.")

    def stop(self) -> None:
        if self._process is None:
            return
        if self._process.poll() is not None:
            return

        logger.info("recorder_stop")
        # Send 'q' for graceful ffmpeg shutdown
        try:
            self._process.stdin.write(b"q")
            self._process.stdin.flush()
            self._process.wait(timeout=10)
        except Exception:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()

        rc = self._process.returncode
        self._process = None
        if rc and rc != 255:  # ffmpeg often returns 255 on 'q'
            logger.warning("recorder_exit_code", returncode=rc)

    def pause(self) -> None:
        if not self.is_recording or self._paused:
            return
        self._process.send_signal(signal.SIGSTOP)
        self._paused = True
        logger.info("recorder_paused")

    def resume(self) -> None:
        if not self.is_recording or not self._paused:
            return
        self._process.send_signal(signal.SIGCONT)
        self._paused = False
        logger.info("recorder_resumed")
