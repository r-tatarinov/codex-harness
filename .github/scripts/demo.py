import argparse
import json
import tempfile
from dataclasses import asdict, replace
from difflib import unified_diff
from pathlib import Path

from codex_harness.checks.analyzers.ruff.adapter import RuffAdapter
from codex_harness.checks.analyzers.schema import SourceDocument, ToolFinding
from codex_harness.checks.config.loader import ConfigurationLoader
from codex_harness.checks.config.schema import ToolConfig
from codex_harness.checks.regression import DefaultRegressionPolicy


class QualityDemo:
    def __init__(self) -> None:
        self.adapter = RuffAdapter()
        self.policy = DefaultRegressionPolicy()

    def generate(self, root: Path) -> dict:
        configuration = ConfigurationLoader(root / "quality.toml").load()
        tool = replace(
            configuration.tools["ruff"],
            use_project_config=False,
            rules={"select": ("F401",)},
        )
        catalog = "import os\n\nCATALOG = ['Standard', 'Express']\n"
        before = "def shipping_cost(weight):\n    return weight * 5\n"
        changed = "import json\n\n\ndef shipping_cost(weight):\n    return weight * 4\n"
        fixed = "def shipping_cost(weight):\n    return weight * 4\n"
        old = self.analyze(root, {"catalog.py": catalog, "shipping.py": before}, tool)
        states = []
        counts: list[int] = []
        for source in (before, changed, fixed):
            findings = self.analyze(
                root, {"catalog.py": catalog, "shipping.py": source}, tool
            )
            regressions = self.policy.compare(old, findings)
            counts.append(len(regressions))
            states.append(
                {
                    "source": source,
                    "diff": list(
                        unified_diff(
                            before.splitlines(),
                            source.splitlines(),
                            fromfile="a/shipping.py",
                            tofile="b/shipping.py",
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
        return {"catalog": catalog, "states": states}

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
