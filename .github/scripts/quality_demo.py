import argparse
import json
import tempfile
from dataclasses import asdict, replace
from difflib import unified_diff
from pathlib import Path

from codex_harness.checks.analyzers.ruff.ruff_adapter import RuffAdapter
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.config.tool_config import ToolConfig
from codex_harness.checks.default_regression_policy import DefaultRegressionPolicy


class QualityDemo:
    CONFIGURATION_LOADER = ConfigurationLoader
    DEFAULT_REGRESSION_POLICY = DefaultRegressionPolicy
    RUFF_ADAPTER = RuffAdapter

    def __init__(self) -> None:
        self.adapter = self.RUFF_ADAPTER()
        self.policy = self.DEFAULT_REGRESSION_POLICY()

    def generate(self, root: Path) -> dict:
        configuration = self.CONFIGURATION_LOADER(root / "quality.toml").load()
        tool = replace(
            configuration.tools["ruff"],
            use_project_config=False,
            rules={"select": ("F401",)},
        )
        preview = 'import os\n\nTITLE = "Hello World"\n'
        header = "import re\n\n\n"
        before = (
            header
            + 'def slugify(text):\n    return re.sub(r"\\s+", "-", text.lower())\n'
        )
        fixed = 'def slugify(text):\n    return "-".join(text.lower().split())\n'
        original = before.splitlines()
        baseline = None
        states = []
        counts: list[int] = []
        for source in (before, header + fixed, fixed):
            findings = self.analyze(
                root, {"preview.py": preview, "slug.py": source}, tool
            )
            if baseline is None:
                baseline = findings
            regressions = self.policy.compare(baseline, findings)
            counts.append(len(regressions))
            states.append(
                {
                    "source": source,
                    "diff": list(
                        unified_diff(
                            original,
                            source.splitlines(),
                            fromfile="a/slug.py",
                            tofile="b/slug.py",
                            n=len(original),
                            lineterm="",
                        )
                    ),
                    "findings": [
                        {
                            **asdict(item),
                            "path": Path(item.path).name,
                            "new": item in regressions,
                        }
                        for item in findings
                    ],
                }
            )
        assert counts == [0, 1, 0]
        return {"preview": preview, "states": states}

    def analyze(
        self, root: Path, sources: dict[str, str], config: ToolConfig
    ) -> list[ToolFinding]:
        documents = tuple(
            SourceDocument(root / name, source, root)
            for name, source in sources.items()
        )
        return self.adapter.analyze(documents, config, baseline=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="harness-demo-") as directory:
        demo = QualityDemo()
        values = demo.generate(Path(directory))
    options.output.write_text(json.dumps(values, indent=2) + "\n", encoding="utf-8")
