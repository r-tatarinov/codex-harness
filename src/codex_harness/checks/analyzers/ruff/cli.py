import sys
from pathlib import Path

from codex_harness.checks.analyzers.source_document import SourceDocument

from .ruff_finding import RuffFinding
from .ruff_process import RuffProcess


def main() -> int:
    process = RuffProcess()
    findings: list[RuffFinding] = []
    for path in map(Path, sys.argv[1:]):
        if path.suffix == ".py" and path.is_file():
            document = SourceDocument(path, path.read_bytes().decode("utf-8"))
            findings.extend(process.run_check(document))
    if not findings:
        return 0
    print(
        "\n".join(
            f"{finding.path}:{finding.line}:{finding.column}: {finding.code} {finding.message}"
            for finding in findings
        )
    )
    return 1
