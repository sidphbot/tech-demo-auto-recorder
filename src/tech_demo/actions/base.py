"""Abstract base action handler and registry."""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel

from tech_demo.engine.context import RunContext
from tech_demo.errors import TechDemoError

_REGISTRY: dict[str, type["ActionHandler"]] = {}


class ActionHandler(ABC):
    @abstractmethod
    def execute(self, action: BaseModel, ctx: RunContext) -> None:
        """Execute the action, mutating ctx as needed."""

    def validate_preconditions(self, action: BaseModel, ctx: RunContext) -> None:
        """Override to check preconditions before execution. Raise on failure."""


def register(action_name: str):
    """Decorator to register a handler class for an action name."""

    def decorator(cls: type[ActionHandler]) -> type[ActionHandler]:
        _REGISTRY[action_name] = cls
        return cls

    return decorator


def get_handler(action_name: str) -> ActionHandler:
    """Instantiate and return the handler for the given action name."""
    cls = _REGISTRY.get(action_name)
    if cls is None:
        raise TechDemoError(f"No handler registered for action: {action_name}")
    return cls()
