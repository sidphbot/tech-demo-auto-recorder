"""Tests for workflow model validation."""

import pytest
from pydantic import ValidationError

from tech_demo.models.workflow import Segment, Settings, Workflow


class TestWorkflow:
    def test_minimal_workflow(self):
        wf = Workflow(name="test")
        assert wf.name == "test"
        assert wf.version == 1
        assert wf.segments == []

    def test_full_workflow(self, minimal_workflow_dict):
        wf = Workflow.model_validate(minimal_workflow_dict)
        assert wf.name == "Test Workflow"
        assert len(wf.segments) == 1
        assert len(wf.segments[0].actions) == 3

    def test_requires_name(self):
        with pytest.raises(ValidationError):
            Workflow.model_validate({"segments": []})


class TestSettings:
    def test_defaults(self):
        s = Settings()
        assert s.resolution == "1920x1080"
        assert s.framerate == 30
        assert s.recording_mode == "full_screen"

    def test_custom_settings(self):
        s = Settings(resolution="1280x720", framerate=60)
        assert s.resolution == "1280x720"
        assert s.framerate == 60


class TestSegment:
    def test_empty_segment(self):
        seg = Segment(name="test")
        assert seg.actions == []
