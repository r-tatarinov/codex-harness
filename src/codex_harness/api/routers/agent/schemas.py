from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ...agent.mcp_schema import McpOverride
from ...agent.permission_schema import AccessMode


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Listing(Input):
    archived: bool = False
    search: str = Field(default="", max_length=256)
    cursor: str | None = None


class WorkspaceScope(Input):
    workspace: str = Field(pattern="^(global|[0-9a-f]{64})$")


class NewThread(WorkspaceScope):
    mcp: list[McpOverride] = Field(default_factory=list, max_length=100)
    access: AccessMode | None = None
    confirmed: bool = False


class Thread(Input):
    thread: str = Field(pattern="^[a-zA-Z0-9_-]{1,128}$")


class HistoryPage(Thread):
    cursor: str | None = None
    direction: Literal["asc", "desc"] = "desc"


class ItemOutput(Thread):
    turn: str
    item: str
    page: int = Field(ge=0)


class Change(Thread):
    action: Literal["rename", "archive", "restore", "delete"]
    title: str = Field(default="", max_length=240)
    confirmed: bool = False


class Attachment(Input):
    name: str = Field(max_length=255)
    value: str = Field(max_length=900000)


class TurnOptions(Thread):
    model: str
    effort: str = ""
    mode: Literal["default", "plan"] = "default"


class Prompt(TurnOptions):
    skills: list[Annotated[str, Field(min_length=1, max_length=4096)]] = Field(
        default_factory=list, max_length=8
    )
    text: str = Field(min_length=1, max_length=150000)
    files: list[Attachment] = Field(default_factory=list, max_length=8)
    plan: str | None = None
    client_id: str | None = Field(default=None, pattern="^[a-zA-Z0-9_-]{1,128}$")


class Steering(Thread):
    skills: list[Annotated[str, Field(min_length=1, max_length=4096)]] = Field(
        default_factory=list, max_length=8
    )
    turn: str = Field(min_length=1, max_length=128)
    text: str = Field(min_length=1, max_length=150000)
    files: list[Attachment] = Field(default_factory=list, max_length=8)
    client_id: str | None = Field(default=None, pattern="^[a-zA-Z0-9_-]{1,128}$")


Answers = dict[str, Annotated[str, Field(max_length=16384)]]


class QuestionReply(TurnOptions):
    item: str
    turn: str
    answers: Answers


class Reply(Thread):
    key: str
    accept: bool
    answers: Answers = Field(default_factory=dict)
    decision: str | None = Field(default=None, max_length=32)


class Notes(WorkspaceScope):
    text: str | None = Field(default=None, max_length=16000)


class WorkspaceMemory(WorkspaceScope):
    enabled: bool | None = None


class MemoryChoice(Thread):
    enabled: bool


class Goal(Thread):
    objective: str | None = Field(default=None, max_length=8000)
    budget: int | None = Field(default=None, ge=1)
