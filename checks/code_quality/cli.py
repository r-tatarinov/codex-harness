import sys
from pathlib import Path

from ..analyzers.orchestrator import AnalyzerOrchestrator
from ..analyzers.registry import BUILTIN_ANALYZERS
from ..config import CONFIG_PATH, HARNESS_ROOT
from ..config.loader import ConfigurationLoader


def main() -> int:
    paths = list(map(Path, sys.argv[1:]))
    try:
        orchestrator = AnalyzerOrchestrator(
            ConfigurationLoader(CONFIG_PATH).load_for(Path.cwd(), HARNESS_ROOT),
            (cls() for cls in BUILTIN_ANALYZERS),
        )
        findings = orchestrator.analyze_files(paths)
    except (OSError, SyntaxError, TypeError, ValueError, KeyError, RuntimeError) as exc:
        print(f"cannot analyze files: {exc}", file=sys.stderr)
        return 1
    if not findings:
        return 0
    lines = ["CODE QUALITY CHECK FAILED"]
    lines.extend(
        f"- {finding.path}:{finding.line}:{finding.column}: [{finding.tool}] {finding.code} {finding.message}"
        for finding in findings
    )
    print("\n".join(lines))
    return 1
