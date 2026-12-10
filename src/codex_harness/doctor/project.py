import tomllib
from pathlib import Path

from ..checks.analyzers.catalog import CONFIGURATIONS
from ..checks.analyzers.frontend.installation import probe
from ..checks.analyzers.frontend.process import NodeProcess
from ..checks.config import CONFIG_PATH, HARNESS_ROOT
from ..checks.config.defaults import DEFAULT_CONFIG
from ..checks.config.transformations import merge
from ..checks.config.validation import ConfigurationValidator
from ..checks.projects.files import ProjectLocator
from ..checks.projects.policy import ProjectPolicy
from .schema import Check


class ProjectInspector:
    def __init__(self, process: NodeProcess) -> None:
        self._process = process

    def inspect(self, cwd: Path) -> list[Check]:
        root = ProjectLocator(HARNESS_ROOT).find(cwd)
        if root is None:
            return []
        try:
            defaults = tomllib.loads(DEFAULT_CONFIG.read_text())
            overrides = (
                tomllib.loads(CONFIG_PATH.read_text()) if CONFIG_PATH.exists() else {}
            )
            original = ConfigurationValidator(CONFIGURATIONS).validate(
                merge(defaults, overrides)
            )
            policy = ProjectPolicy(root, HARNESS_ROOT)
            settings = policy.bind(original, approved=False)
            checks = []
            try:
                policy.verify(policy.load())
                checks.append(Check("Project policy", "PASS", str(root)))
            except ValueError as exc:
                checks.append(Check("Project policy", "FAIL", str(exc)))
            for name in ("eslint", "prettier", "tsc", "vue-tsc"):
                config = settings.tools[name]
                if not config.enabled:
                    continue
                try:
                    probe(self._process, config)
                    checks.append(
                        Check(
                            name,
                            "PASS",
                            "Local packages and Node engine requirements checked",
                        )
                    )
                except (OSError, RuntimeError, ValueError) as exc:
                    checks.append(Check(name, "FAIL", str(exc)))
            return checks
        except (OSError, ValueError, TypeError, KeyError) as exc:
            return [Check("Project", "FAIL", str(exc))]
