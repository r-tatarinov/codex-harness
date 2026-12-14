from dataclasses import dataclass


@dataclass(frozen=True)
class PythonTarget:
    executable: str
    prefix: str
    scripts: str
    version: str | None
    managed: bool
