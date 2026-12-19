import os
import shutil
from pathlib import Path

from codex_harness.doctor.parsing import HookConfiguration

from ..checks.analyzers.catalog import CONFIGURATIONS
from ..checks.config import HARNESS_ROOT
from ..checks.config.loader import ConfigurationLoader
from ..checks.config.schema import QualityConfig
from ..checks.config.validation import ConfigurationValidator
from ..checks.projects.files import ProjectLocator
from ..checks.projects.global_policy import GlobalPolicy
from .schema import Check, Installation


class HookConfigurationInspector:
    def __init__(self, cwd: Path | None, installation: Installation) -> None:
        self._cwd = cwd
        self.parser = HookConfiguration()
        self._installation = installation
        self._counts = {"PreToolUse": 0, "PostToolUse": 0}
        if cwd is None:
            policy = GlobalPolicy(HARNESS_ROOT)
            full_checks = policy.enabled
        else:
            locator = ProjectLocator(HARNESS_ROOT)
            full_checks = locator.find(cwd) is not None
        if full_checks:
            self._counts.update({"UserPromptSubmit": 0, "Stop": 0, "SessionStart": 0})
        self._errors: list[str] = []
        self._sources: list[str] = []
        self._states: dict[str, dict] = {}
        self._handler_ids: set[str] = set()

    def inspect(self) -> list[Check]:
        home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")).resolve()
        for path in self.parser.source_paths(self._cwd, home):
            self._inspect_source(path)
        self._check_registrations()
        checks = [
            self._configuration_result(),
            Check(
                "Trust",
                "UNKNOWN",
                "Active-session layers, plugin/managed sources and current hook trust are not confirmed. Review both Harness definitions and project trust in Codex /hooks; restart after changes.",
            ),
        ]
        if self._counts.get("SessionStart") == 0:
            checks.append(
                Check(
                    "Context refresh",
                    "UNKNOWN",
                    "Add SessionStart with matcher ^compact$ through setup to restore engineering guidance immediately after compaction. Existing quality gates remain active.",
                )
            )
        return checks

    def _inspect_source(self, path: Path) -> None:
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError as exc:
            self._errors.append(f"Cannot read {path}: {type(exc).__name__}")
            return
        self._sources.append(str(path))
        try:
            raw = self.parser.parse_hook_source(path, text)
            if raw.get("features", {}).get("hooks") is False:
                self._errors.append(f"Hooks disabled in {path}")
            self._inspect_hooks(raw["hooks"], path)
        except (ValueError, TypeError, AttributeError) as exc:
            self._errors.append(f"Invalid configuration {path}: {exc}")

    def _inspect_hooks(self, hooks: dict, path: Path) -> None:
        for event in self._counts:
            for position, group, handler in self.parser.harness_handlers(hooks, event):
                self._counts[event] += 1
                self._handler_ids.add(
                    f"{path}:{self.parser.event_key(event)}:{position}"
                )
                self._inspect_handler(
                    group, handler, event, f"{path}:{event}:{position}"
                )
        self._states.update(hooks.get("state", {}))

    def _inspect_handler(
        self, group: dict, handler: dict, event: str, location: str
    ) -> None:
        self._errors.extend(
            f"{location}: {error}"
            for error in self.parser.handler_errors(group, handler, event)
        )
        tokens = self.parser.command_tokens(self.parser.effective_command(handler))
        expected = (
            self._installation.pre
            if event in {"PreToolUse", "UserPromptSubmit", "SessionStart"}
            else self._installation.post
        )
        resolved = shutil.which(tokens[0]) if len(tokens) == 1 else None
        if resolved is None or Path(resolved).resolve() != expected.resolve():
            self._errors.append(
                f"{location}: replace command with {expected}; direct .py and shell wrappers are unsupported"
            )

    def _check_registrations(self) -> None:
        for key in self._handler_ids:
            if self._states.get(key, {}).get("enabled") is False:
                self._errors.append(f"Disabled Harness hook {key}; inspect /hooks")
        for event, count in self._counts.items():
            if event == "SessionStart" and count == 0:
                continue
            if count != 1:
                self._errors.append(
                    f"{event}: expected one Harness handler, found {count}"
                )

    def _configuration_result(self) -> Check:
        if self._errors:
            return Check("Configuration", "FAIL", "; ".join(self._errors))
        sources = ", ".join(self._sources)
        return Check("Configuration", "PASS", f"Inspected sources: {sources}")


class QualityConfigurationInspector:
    LOADER = ConfigurationLoader

    def __init__(self) -> None:
        self.validator = ConfigurationValidator(CONFIGURATIONS)

    def inspect(
        self, path: Path, *, values: dict | None = None
    ) -> tuple[Check, QualityConfig | None]:
        try:
            if values is None:
                loader = self.LOADER(path, validator=self.validator)
                values = loader.merged_values()
            settings = self.validator.validate(values)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            return (Check("Quality config", "FAIL", f"{path}: {exc}"), None)
        names = (
            ", ".join(tool.name for tool in settings.enabled_tools)
            or "none (NOT_APPLICABLE)"
        )
        message = f"Enabled analyzers: {names}; configuration was not modified"
        return (Check("Quality config", "PASS", message), settings)
