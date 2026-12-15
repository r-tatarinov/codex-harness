from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ComparisonKind = Literal["occurrence", "metric"]


@dataclass(frozen=True)
class SourceDocument:
    path: Path
    source: str
    cwd: Path | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "path", self.path.resolve())

    @property
    def working_directory(self) -> Path:
        return self.cwd or self.path.parent


@dataclass(frozen=True)
class ToolFinding:
    tool: str
    code: str
    message: str
    path: str
    line: int
    column: int = 1
    comparison: ComparisonKind = "occurrence"
    symbol: str | None = None
    value: int | None = None
    limit: int | None = None

    def __post_init__(self) -> None:
        if any(
            not isinstance(value, str) or not value
            for value in (self.tool, self.code, self.message, self.path)
        ):
            raise ValueError("finding identity fields must be non-empty strings")
        if self.comparison not in {"occurrence", "metric"}:
            raise ValueError("unknown finding comparison kind")
        if any(
            type(value) is not int or value < 1 for value in (self.line, self.column)
        ):
            raise ValueError("finding locations must be positive")
        if self.comparison != "metric":
            return
        if (
            not isinstance(self.symbol, str)
            or not self.symbol
            or any(
                type(value) is not int or value < 0
                for value in (self.value, self.limit)
            )
        ):
            raise ValueError("metric findings require symbol, value, and limit")

    @property
    def occurrence_key(self) -> tuple[str, str, str, str]:
        return self.path, self.tool, self.code, self.message

    @property
    def metric_key(self) -> tuple[str, str, str, str | None]:
        return self.path, self.tool, self.code, self.symbol

    @property
    def metric_value(self) -> int:
        assert self.value is not None
        return self.value

    def display(self) -> str:
        location = f"{self.path}:{self.line}:{self.column}"
        line = f"- {location}: {self.code} {self.message}"
        if self.comparison == "metric":
            return f"{line} [{self.symbol}: {self.value} > {self.limit}]"
        return line
