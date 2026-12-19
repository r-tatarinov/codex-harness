from typing import Literal

from pydantic import BaseModel, JsonValue

from codex_harness.api.routers.rules.schemas import Control, RuleSection


class Rule(BaseModel):
    code: str
    analyzer: str
    languages: tuple[str, ...]
    section: RuleSection
    key: str
    scope: Literal["python", "project"]
    kind: Control
    choices: tuple[str, ...] = ()
    default: JsonValue
    value: JsonValue
    modified: bool
    mandatory: bool
    enabled: bool
    inherits_when_off: bool = False
    description: str | None = None
