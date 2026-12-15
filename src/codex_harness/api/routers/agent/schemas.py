from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Listing(Input):
    archived: bool = False
    search: str = Field(default="", max_length=256)
    cursor: str | None = None


class WorkspaceScope(Input):
    workspace: str = Field(pattern="^(global|[0-9a-f]{64})$")


class Thread(Input):
    thread: str = Field(pattern="^[a-zA-Z0-9_-]{1,128}$")


class HistoryPage(Thread):
    cursor: str | None = None


class Change(Thread):
    action: Literal["rename", "archive", "restore", "delete"]
    title: str = Field(default="", max_length=240)
    confirmed: bool = False


class Attachment(Input):
    name: str = Field(max_length=255)
    value: str = Field(max_length=900000)


class Prompt(Thread):
    text: str = Field(min_length=1, max_length=150000)
    model: str
    effort: str = ""
    mode: Literal["default", "plan"] = "default"
    files: list[Attachment] = Field(default_factory=list, max_length=8)


class Reply(Thread):
    key: str
    accept: bool
    answers: dict[str, Annotated[str, Field(max_length=16384)]] = Field(
        default_factory=dict
    )


class Notes(WorkspaceScope):
    text: str | None = Field(default=None, max_length=16000)


class WorkspaceMemory(WorkspaceScope):
    enabled: bool | None = None


class MemoryChoice(Thread):
    enabled: bool


class Goal(Thread):
    objective: str | None = Field(default=None, max_length=8000)
    budget: int | None = Field(default=None, ge=1)
