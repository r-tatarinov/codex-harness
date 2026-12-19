import json
import os
import subprocess
import sys
import tempfile

from codex_harness.checks.analyzers.analyzer_deadline import AnalyzerDeadline
from codex_harness.checks.analyzers.analyzer_process import AnalyzerProcess
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.config.tool_config import ToolConfig

from .configuration import NEGATIVE_FLAGS


class MypyProcess:
    ANALYZER_DEADLINE = AnalyzerDeadline
    PROCESS = AnalyzerProcess

    def __init__(self, config: ToolConfig) -> None:
        self.config = config
        self._process = self.PROCESS()

    def run_check(self, document: SourceDocument) -> list[dict]:
        path = str(document.path)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=document.path.suffix,
            delete_on_close=False,
        ) as shadow:
            shadow.write(document.source)
            shadow.close()
            result = self._process.run(
                [
                    sys.executable,
                    "-m",
                    "mypy",
                    *self._options(),
                    "--shadow-file",
                    path,
                    shadow.name,
                    path,
                ],
                payload=None,
                root=document.working_directory,
                timeout=self.config.timeout_seconds,
            )
        return self._output(result)

    def run_project_check(self, documents: tuple[SourceDocument, ...]) -> list[dict]:
        deadline = self.ANALYZER_DEADLINE(self.config)
        options = [*self._options(), f"--cache-dir={os.devnull}", "--num-workers=0"]
        paths = [str(document.path) for document in documents]
        root = documents[0].working_directory
        command = [
            sys.executable,
            "-X",
            "utf8",
            "-c",
            "import json,sys; from mypy.main import main; main(args=json.load(sys.stdin))",
        ]
        result = deadline.run(command, json.dumps([*options, "--", *paths]), root)
        if result.returncode == 2 and "Duplicate module named " in result.stdout:
            arguments = [*options, "--explicit-package-bases", "--", *paths]
            result = deadline.run(command, json.dumps(arguments), root)
        return self._output(result)

    def _output(self, result: subprocess.CompletedProcess[str]) -> list[dict]:
        error = result.stderr.strip()
        if result.returncode not in (0, 1, 2):
            raise RuntimeError(
                error
                or result.stdout.strip()
                or f"MyPy failed with exit code {result.returncode}"
            )
        if error:
            raise RuntimeError(f"MyPy returned unexpected stderr: {error}")
        messages = self.parse_messages(result.stdout)
        if result.returncode and (not messages):
            raise RuntimeError("MyPy failed without diagnostics")
        if result.returncode == 2 and any(
            item.get("code") != "syntax" for item in messages
        ):
            raise RuntimeError(result.stdout.strip())
        return messages

    def _options(self) -> list[str]:
        command = [
            "--output=json",
            "--show-error-codes",
            "--no-error-summary",
            "--no-pretty",
            "--no-color-output",
            "--no-incremental",
        ]
        if not self.config.use_project_config:
            command.append("--config-file=")
        for key, codes in self.config.rules.items():
            command.extend(f"--{key.replace('_', '-')}={code}" for code in codes)
        for name, value in self.config.options.items():
            flag = f"--{name.replace('_', '-')}"
            if value is not False:
                command.append(flag if value is True else f"{flag}={value}")
            elif name in NEGATIVE_FLAGS:
                command.append(NEGATIVE_FLAGS[name])
        return command

    def parse_messages(self, output: str) -> list[dict]:
        try:
            items = [json.loads(line) for line in output.splitlines() if line.strip()]
        except json.JSONDecodeError as exc:
            raise RuntimeError("MyPy returned malformed JSON output") from exc
        if any(not isinstance(item, dict) for item in items):
            raise RuntimeError("MyPy returned malformed JSON output")
        return items
