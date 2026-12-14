import json
import subprocess
from pathlib import Path

from ...config.schema import ToolConfig
from ..process import AnalyzerProcess
from ..schema import SourceDocument
from .environment import FrontendEnvironment
from .normalization import parse_output


class NodeProcess:
    def execute(
        self, name: str, documents: tuple[SourceDocument, ...], config: ToolConfig
    ) -> list[dict]:
        root = str(config.options["root"])
        node = FrontendEnvironment(Path(root)).executable("node")
        if node is None:
            raise RuntimeError(
                "Node.js is missing; install it yourself or disable frontend checks"
            )
        request = {
            "tool": name,
            "root": root,
            "options": config.options,
            "project_config": config.use_project_config,
            "documents": [{"path": str(d.path), "source": d.source} for d in documents],
        }
        try:
            result = AnalyzerProcess().run(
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
        return parse_output(name, result.stdout)
