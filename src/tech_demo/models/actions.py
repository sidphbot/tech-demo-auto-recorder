"""Discriminated union of all workflow action types."""

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field


# --- Terminal actions (CLI layer) ---


class TerminalOpen(BaseModel):
    action: Literal["terminal.open"]
    session_name: str = "default"
    working_dir: str = "~"


class TerminalRun(BaseModel):
    action: Literal["terminal.run"]
    session: str = "default"
    command: str
    expect_output: str | None = None
    timeout: float = 30.0


class TerminalType(BaseModel):
    action: Literal["terminal.type"]
    session: str = "default"
    text: str
    keystroke_delay_ms: int = 80
    send_enter: bool = True


class TerminalWait(BaseModel):
    action: Literal["terminal.wait"]
    seconds: float


class TerminalVerify(BaseModel):
    action: Literal["terminal.verify"]
    session: str = "default"
    pattern: str
    timeout: float = 5.0


class TerminalClose(BaseModel):
    action: Literal["terminal.close"]
    session: str = "default"


# --- GUI actions (GUI layer) ---


class GuiFocusWindow(BaseModel):
    action: Literal["gui.focus_window"]
    window_name: str


class GuiNavigateUrl(BaseModel):
    action: Literal["gui.navigate_url"]
    url: str
    browser: str = "firefox"


class GuiScroll(BaseModel):
    action: Literal["gui.scroll"]
    direction: Literal["up", "down"] = "down"
    amount: int = 5


class GuiClick(BaseModel):
    action: Literal["gui.click"]
    x: int
    y: int
    button: Literal["left", "right", "middle"] = "left"


class GuiClickText(BaseModel):
    action: Literal["gui.click_text"]
    text: str


class GuiKey(BaseModel):
    action: Literal["gui.key"]
    keys: str


class GuiWait(BaseModel):
    action: Literal["gui.wait"]
    seconds: float


# --- Recording control ---


class RecordingPause(BaseModel):
    action: Literal["recording.pause"]


class RecordingResume(BaseModel):
    action: Literal["recording.resume"]


# --- Annotation ---


class AnnotateCaption(BaseModel):
    action: Literal["annotate.caption"]
    text: str
    position: Literal["top", "bottom", "center"] = "bottom"
    duration: float = 3.0


# --- Discriminated union ---

Action = Annotated[
    Union[
        TerminalOpen,
        TerminalRun,
        TerminalType,
        TerminalWait,
        TerminalVerify,
        TerminalClose,
        GuiFocusWindow,
        GuiNavigateUrl,
        GuiScroll,
        GuiClick,
        GuiClickText,
        GuiKey,
        GuiWait,
        RecordingPause,
        RecordingResume,
        AnnotateCaption,
    ],
    Field(discriminator="action"),
]
