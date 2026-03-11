"""Tests for the workflow runner."""

import pytest

from tech_demo.engine.runner import load_workflow
from tech_demo.errors import WorkflowValidationError


class TestLoadWorkflow:
    def test_load_valid_workflow(self, tmp_path):
        wf_file = tmp_path / "test.yaml"
        wf_file.write_text(
            """
name: "Test"
segments:
  - name: "seg1"
    actions:
      - action: "terminal.wait"
        seconds: 0.1
"""
        )
        wf = load_workflow(wf_file)
        assert wf.name == "Test"
        assert len(wf.segments) == 1

    def test_load_missing_file(self):
        with pytest.raises(WorkflowValidationError, match="File not found"):
            load_workflow("/nonexistent/file.yaml")

    def test_load_invalid_yaml(self, tmp_path):
        wf_file = tmp_path / "bad.yaml"
        wf_file.write_text("{unclosed: [bracket")
        with pytest.raises(WorkflowValidationError):
            load_workflow(wf_file)

    def test_load_non_mapping(self, tmp_path):
        wf_file = tmp_path / "list.yaml"
        wf_file.write_text("- item1\n- item2")
        with pytest.raises(WorkflowValidationError, match="must be a YAML mapping"):
            load_workflow(wf_file)

    def test_load_invalid_schema(self, tmp_path):
        wf_file = tmp_path / "bad_schema.yaml"
        wf_file.write_text(
            """
name: "Test"
segments:
  - name: "seg1"
    actions:
      - action: "invalid.action"
"""
        )
        with pytest.raises(WorkflowValidationError):
            load_workflow(wf_file)
