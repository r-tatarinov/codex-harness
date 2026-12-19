import importlib.metadata
import os
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

from .check import Check
from .installation import Installation


class InstallationInspector:
    def inspect(self) -> tuple[Installation, list[Check]]:
        distribution = importlib.metadata.distribution("codex-harness")
        scripts = self.scripts()
        suffix = ".exe" if os.name == "nt" else ""
        installation = Installation(
            Path(sys.executable),
            scripts / f"codex-harness-pre-tool{suffix}",
            scripts / f"codex-harness-post-tool{suffix}",
            distribution.version,
        )
        checks = [
            self._entry_points(installation, distribution),
            self._package(installation.version),
        ]
        return installation, checks

    def scripts(self) -> Path:
        scripts = Path(sysconfig.get_paths()["scripts"])
        if "deb_system" not in sysconfig.get_scheme_names():
            return scripts
        system = sysconfig.get_paths(scheme="deb_system")
        distribution = importlib.metadata.distribution("codex-harness")
        location = Path(str(distribution.locate_file(""))).resolve()
        if location == Path(system["purelib"]).resolve():
            return Path(system["scripts"])
        return scripts

    def _entry_points(
        self, installation: Installation, distribution: importlib.metadata.Distribution
    ) -> Check:
        scripts = installation.pre.parent
        suffix = installation.pre.suffix
        expected = {
            "codex-harness": "codex_harness.cli:main",
            "codex-harness-check": "codex_harness.checks.code_quality:main",
            "codex-harness-ruff": "codex_harness.checks.analyzers.ruff.cli:main",
            "codex-harness-pre-tool": "codex_harness.hooks.cli:pre_tool",
            "codex-harness-post-tool": "codex_harness.hooks.cli:post_tool",
        }
        actual = {item.name: item.value for item in distribution.entry_points}
        errors = [
            name
            for name, target in expected.items()
            if actual.get(name) != target
            or not os.access(scripts / (name + suffix), os.X_OK)
        ]
        errors.extend(self._interpreter_errors(installation))
        if errors:
            return Check(
                "Entry points", "FAIL", "Missing or incorrect: " + ", ".join(errors)
            )
        return Check("Entry points", "PASS", str(scripts))

    def _interpreter_errors(self, installation: Installation) -> list[str]:
        if os.name == "nt":
            return []
        errors = []
        for path in (installation.pre, installation.post):
            if not path.is_file():
                continue
            first_line = path.read_text(encoding="utf-8").partition("\n")[0]
            interpreter = Path(first_line.removeprefix("#!").strip())
            if (
                interpreter.parent != path.parent
                or not interpreter.is_file()
                or interpreter.resolve() != installation.python.resolve()
            ):
                errors.append(
                    f"{path.name}: interpreter does not match this environment"
                )
        return errors

    def _package(self, version: str) -> Check:
        with tempfile.TemporaryDirectory(prefix="harness-import-") as directory:
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    (
                        "import black, flake8, mypy, pylint; "
                        "import codex_harness.hooks.hook_runtime; "
                        "import codex_harness.doctor.harness_doctor; "
                        "from codex_harness.checks.analyzers.ruff.ruff_process import RuffProcess; "
                        "from codex_harness.checks.config import defaults; "
                        "assert defaults.DEFAULT_CONFIG.is_file(); "
                        "assert defaults.ENGINEERING_GUIDELINES.is_file(); assert RuffProcess.executable()"
                    ),
                ],
                cwd=directory,
                check=False,
                capture_output=True,
                text=True,
                timeout=30,
            )
        if result.returncode:
            return Check(
                "Package",
                "FAIL",
                "Installed modules/defaults or Ruff are unavailable; repair this installation and dependencies",
            )
        return Check("Package", "PASS", f"{version}, interpreter {sys.executable}")
