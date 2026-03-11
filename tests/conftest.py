"""Shared test fixtures."""

import pytest

from tech_demo.models.workflow import Workflow


@pytest.fixture
def minimal_workflow_dict():
    return {
        "name": "Test Workflow",
        "segments": [
            {
                "name": "seg1",
                "actions": [
                    {"action": "terminal.open", "session_name": "test"},
                    {"action": "terminal.wait", "seconds": 0.1},
                    {"action": "terminal.close", "session": "test"},
                ],
            }
        ],
    }


@pytest.fixture
def minimal_workflow(minimal_workflow_dict):
    return Workflow.model_validate(minimal_workflow_dict)
