import json
import subprocess
from dataclasses import replace
from pathlib import Path
from typing import Literal

from codex_harness.checks.analyzers.analyzer_process import AnalyzerProcess
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.config.tool_config import ToolConfig

from .frontend_environment import FrontendEnvironment


class NodeProcess:
    ANALYZER_PROCESS = AnalyzerProcess
    ENVIRONMENT = FrontendEnvironment

    def __init__(self) -> None:
        self._process = self.ANALYZER_PROCESS()

    def version(self, executable: str, root: Path, timeout: int) -> str:
        result = self._process.run([executable, "--version"], None, root, timeout)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "Node.js version check failed")
        return result.stdout.strip()

    def probe(self, config: ToolConfig) -> None:
        configuration = replace(config, options={**config.options, "probe": True})
        self.execute(config.name, (), configuration)

    def prepare_nuxt(self, settings: QualityConfig) -> None:
        project = settings.project
        if project is None or not project.prepares_nuxt:
            return
        if any((project.path / ".nuxt").glob("tsconfig*.json")):
            return
        tool = settings.tools["vue-tsc" if "vue-tsc" in project.analyzers else "tsc"]
        configuration = replace(
            tool,
            timeout_seconds=project.project_timeout,
            options={**tool.options, "stage": "project"},
        )
        self.execute(tool.name, (), configuration)

    def execute(
        self,
        name: str,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        *,
        action: Literal["check", "format"] = "check",
    ) -> list[dict]:
        root = str(config.options["root"])
        environment = self.ENVIRONMENT(Path(root))
        node = environment.executable("node")
        if node is None:
            raise RuntimeError(
                "Node.js is missing; install it yourself or disable frontend checks"
            )
        request = {
            "tool": name,
            "action": action,
            "root": root,
            "options": config.options,
            "project_config": config.use_project_config,
            "documents": [{"path": str(d.path), "source": d.source} for d in documents],
        }
        try:
            result = self._process.run(
                [node, str(Path(__file__).parent / "assets/runner.mjs")],
                json.dumps(request),
                root,
                config.timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError(
                f"{name} exceeded {config.timeout_seconds}s while checking {len(documents)} files in {root}; no complete result is available"
            ) from exc
        except subprocess.SubprocessError as exc:
            raise RuntimeError(f"{name} execution failed: {exc}") from exc
        if result.returncode:
            raise RuntimeError(
                f"{name}: {result.stderr.strip() or result.stdout.strip()}"
            )
        return self.parse_output(name, result.stdout)

    def parse_output(self, name: str, output: str) -> list[dict]:
        raw = json.loads(output)
        if not isinstance(raw, list) or any(not isinstance(item, dict) for item in raw):
            raise ValueError(f"Invalid {name} output")
        return raw
