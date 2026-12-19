from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict

from codex_harness.checks.analyzers.frontend_catalog import CONFIGURATIONS
from codex_harness.checks.config.configuration_validator import ConfigurationValidator
from codex_harness.workspace.python_tool import PythonTool
from codex_harness.workspace.verification import Verification


class PythonConfig(BaseModel):
    validator: ClassVar[ConfigurationValidator] = ConfigurationValidator(CONFIGURATIONS)
    model_config = ConfigDict(extra="forbid", strict=True)
    schema_version: Literal[1]
    verification: Verification
    tools: dict[str, PythonTool]

    def validated_values(self) -> dict:
        raw = self.model_dump(exclude_none=True)
        self.validator.validate(raw)
        return raw
