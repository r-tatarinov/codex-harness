import re
from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True)
class ModelChoice:
    model: str
    effort: str

    @classmethod
    def parse(cls, data: object, *, allow_default: bool = False) -> Self:
        if not isinstance(data, dict) or data.keys() != {"model", "effort"}:
            raise ValueError("A model and reasoning effort are required")
        model, effort = data["model"], data["effort"]
        if not isinstance(model, str) or not re.fullmatch(
            r"[a-zA-Z0-9._:/-]{1,128}", model
        ):
            raise ValueError("Invalid model identifier")
        if allow_default and effort == "":
            return cls(model, effort)
        if not isinstance(effort, str) or not re.fullmatch(
            r"[a-zA-Z0-9_-]{1,32}", effort
        ):
            raise ValueError("Invalid reasoning effort")
        return cls(model, effort)
