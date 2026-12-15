from pydantic import Field

from ...project_schema import ExplicitConsent
from ..agent.schemas import Input, WorkspaceScope


class Selection(WorkspaceScope):
    keys: list[str] = Field(min_length=1, max_length=2500)


class Record(WorkspaceScope):
    key: str


class Confirmation(Record):
    confirmed: ExplicitConsent


class Monitor(Input):
    thread: str | None = None
    workspace: str | None = None
