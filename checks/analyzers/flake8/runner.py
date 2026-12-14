import json
import subprocess
import sys

from ...config.schema import ToolConfig
from ..schema import SourceDocument, ToolFinding
from .parsing import (
    OUTPUT_FORMAT,
    parse_metric_output,
    parse_regular_output,
    project_output,
)
from .schema import Flake8Finding

FLAKE8_COMMAND = (sys.executable, "-m", "flake8")


def run_regular_check(
    document: SourceDocument, config: ToolConfig
) -> list[ToolFinding]:
    selected = [code for code in config.rules.get("select", ()) if code != "CFQ001"]
    if not selected:
        return []
    options = _regular_options(config, selected)
    result = _execute(document, options, config.timeout_seconds)
    return parse_regular_output(result.stdout, result.returncode, document.path)


def _regular_options(config: ToolConfig, selected: list[str]) -> list[str]:
    options: list[str] = []
    if not config.use_project_config:
        options.append("--isolated")
    if config.plugins:
        options.extend(("--require-plugins", ",".join(config.plugins)))
    options.extend(("--select", ",".join(selected)))
    ignored = config.rules.get("ignore", ())
    if ignored:
        options.extend(("--ignore", ",".join(ignored)))
    for name, value in config.options.items():
        options.append(f"--{name.replace('_', '-')}={value}")
    return options


def run_metric_check(
    document: SourceDocument, config: ToolConfig
) -> list[Flake8Finding]:
    options = _metric_options(config)
    result = _execute(document, options, config.timeout_seconds)
    return parse_metric_output(result.stdout, result.returncode, document.path)


def _metric_options(config: ToolConfig) -> list[str]:
    return [
        "--isolated",
        "--require-plugins",
        "flake8-functions",
        "--disable-noqa",
        "--select",
        "CFQ001",
        "--max-function-length",
        str(config.limits["CFQ001"]),
    ]


def run_project_check(
    documents: tuple[SourceDocument, ...],
    config: ToolConfig,
    timeout: float,
    *,
    metric: bool,
) -> dict[str, str]:
    selected = [code for code in config.rules.get("select", ()) if code != "CFQ001"]
    if not metric and not selected:
        return {}
    payload: object
    if metric:
        command = [
            sys.executable,
            "-m",
            "codex_harness.checks.analyzers.flake8.metric_runner",
        ]
        payload = {
            "limit": config.limits["CFQ001"],
            "documents": [
                {"path": str(document.path), "source": document.source}
                for document in documents
            ],
        }
    else:
        command = [
            sys.executable,
            "-c",
            "import json,sys; from flake8.main.cli import main; raise SystemExit(main(json.load(sys.stdin)))",
        ]
        payload = [
            *_regular_options(config, selected),
            "--jobs=1",
            "--format",
            "%(path)s\x1f" + OUTPUT_FORMAT,
            "--",
            *(str(document.path) for document in documents),
        ]
    try:
        result = subprocess.run(
            command,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            cwd=documents[0].working_directory,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(
            f"Flake8 project check exceeded its {config.timeout_seconds}s budget; no complete result is available"
        ) from exc
    if result.returncode not in (0, 1) or result.stderr.strip():
        raise RuntimeError(result.stderr.strip() or "Flake8 project check failed")
    return project_output(result.stdout, result.returncode, documents)


def _execute(
    document: SourceDocument, options: list[str], timeout: int
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [
            *FLAKE8_COMMAND,
            *options,
            "--format",
            OUTPUT_FORMAT,
            "--stdin-display-name",
            str(document.path),
            "-",
        ],
        input=document.source,
        text=True,
        capture_output=True,
        cwd=document.working_directory,
        check=False,
        timeout=timeout,
    )
    error = result.stderr.strip()
    if result.returncode not in (0, 1):
        raise RuntimeError(error or f"Flake8 failed with exit code {result.returncode}")
    if error:
        raise RuntimeError(f"Flake8 returned unexpected stderr: {error}")
    return result
