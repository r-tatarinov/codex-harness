import math
import time
from dataclasses import replace

from ..config.schema import ToolConfig


class AnalyzerDeadline:
    def __init__(self, config: ToolConfig) -> None:
        self._config = config
        self._end = time.monotonic() + config.timeout_seconds

    def remaining(self) -> float:
        seconds = self._end - time.monotonic()
        if seconds <= 0:
            raise TimeoutError(
                f"{self._config.name} project analysis exceeded {self._config.timeout_seconds}s"
            )
        return seconds

    def configuration(self) -> ToolConfig:
        return replace(self._config, timeout_seconds=math.ceil(self.remaining()))
