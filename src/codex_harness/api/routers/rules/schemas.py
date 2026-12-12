from typing import Literal

from pydantic import BaseModel, JsonValue

RuleSection = Literal["rules", "limits", "options"]
Control = Literal["number", "switch", "list", "choice", "eslint", "readonly"]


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


class Profile(BaseModel):
    id: str
    default: bool
    rules: dict[str, int]
    limits: dict[str, int]
