"""Top-level workflow and segment models."""

from pydantic import BaseModel, Field

from tech_demo.models.actions import Action


class Settings(BaseModel):
    display: str = ":0"
    resolution: str = "1920x1080"
    framerate: int = 30
    output_dir: str = "./output"
    output_filename: str = "demo.mp4"
    shell: str = "/bin/bash"
    recording_mode: str = "full_screen"
    target_window: str | None = None


class Segment(BaseModel):
    name: str
    description: str = ""
    actions: list[Action] = Field(default_factory=list)


class Workflow(BaseModel):
    name: str
    description: str = ""
    version: int = 1
    settings: Settings = Field(default_factory=Settings)
    segments: list[Segment] = Field(default_factory=list)
