import json
import os
import shutil
import signal
import subprocess
from pathlib import Path

from ...config.schema import ToolConfig
from ..schema import SourceDocument


class NodeProcess:
    def execute(
        self, name: str, documents: tuple[SourceDocument, ...], config: ToolConfig
    ) -> list[dict]:
        node = shutil.which("node")
        if node is None:
            raise RuntimeError(
                "Node.js is missing; install it yourself or disable frontend checks"
            )
        root = Path(str(config.options["root"]))
        request = {
            "tool": name,
            "root": str(root),
            "options": config.options,
            "project_config": config.use_project_config,
            "documents": [{"path": str(d.path), "source": d.source} for d in documents],
        }
        try:
            result = self._run(
                [node, str(Path(__file__).parent / "assets/runner.mjs")],
                json.dumps(request),
                root,
                config.timeout_seconds,
            )
        except subprocess.SubprocessError as exc:
            raise RuntimeError(f"{name} execution failed: {exc}") from exc
        if result.returncode:
            raise RuntimeError(
                f"{name}: {result.stderr.strip() or result.stdout.strip()}"
            )
        raw = json.loads(result.stdout)
        if not isinstance(raw, list) or any(not isinstance(item, dict) for item in raw):
            raise ValueError(f"Invalid {name} output")
        return raw

    def _run(
        self, command: list[str], payload: str, root: Path, timeout: int
    ) -> subprocess.CompletedProcess[str]:
        with subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            cwd=root,
            start_new_session=os.name != "nt",
        ) as process:
            try:
                stdout, stderr = process.communicate(payload, timeout=timeout)
            except subprocess.TimeoutExpired:
                self._terminate(process)
                process.communicate()
                raise
            return subprocess.CompletedProcess(
                command, process.returncode, stdout, stderr
            )

    def _terminate(self, process: subprocess.Popen[str]) -> None:
        if os.name == "nt":
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                    check=False,
                )
            finally:
                process.kill()
        else:
            os.killpg(process.pid, signal.SIGKILL)
