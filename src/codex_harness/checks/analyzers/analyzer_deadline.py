import math
import subprocess
import time
from dataclasses import replace
from pathlib import Path

from codex_harness.checks.config.tool_config import ToolConfig

from .analyzer_process import AnalyzerProcess


class AnalyzerDeadline:
    PROCESS = AnalyzerProcess

    def __init__(
        self, config: ToolConfig, process: AnalyzerProcess | None = None
    ) -> None:
        self._config = config
        self._process = process or self.PROCESS()
        self._end = time.monotonic() + config.timeout_seconds
        self._message = (
            f"{config.name} project analysis exceeded {config.timeout_seconds}s"
        )

    def run(
        self, command: list[str], payload: str, root: Path
    ) -> subprocess.CompletedProcess[str]:
        try:
            return self._process.run(command, payload, root, self.remaining())
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(self._message) from exc

    def configuration(self) -> ToolConfig:
        return replace(self._config, timeout_seconds=math.ceil(self.remaining()))

    def remaining(self) -> float:
        seconds = self._end - time.monotonic()
        if seconds <= 0:
            raise TimeoutError(self._message)
        return seconds
