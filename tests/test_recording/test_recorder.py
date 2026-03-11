"""Tests for the recorder module."""

from tech_demo.recording.recorder import Recorder


class TestRecorder:
    def test_initial_state(self):
        r = Recorder(output_path="/tmp/test.mp4")
        assert not r.is_recording
        assert r.output_path == "/tmp/test.mp4"
        assert r.resolution == "1920x1080"

    def test_stop_when_not_recording(self):
        r = Recorder()
        r.stop()  # should not raise
