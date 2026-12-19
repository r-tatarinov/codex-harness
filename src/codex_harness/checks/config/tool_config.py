from dataclasses import dataclass


@dataclass(frozen=True)
class ToolConfig:
    name: str
    enabled: bool
    use_project_config: bool
    timeout_seconds: int
    plugins: tuple[str, ...]
    rules: dict[str, tuple[str, ...]]
    limits: dict[str, int]
    options: dict[str, object]
