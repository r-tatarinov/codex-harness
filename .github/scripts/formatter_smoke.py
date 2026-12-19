import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from codex_harness.checks.analyzers.analyzer_orchestrator import AnalyzerOrchestrator
from codex_harness.checks.analyzers.registry import BUILTIN_ANALYZERS
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.config.paths import CONFIG_PATH, HARNESS_ROOT
from codex_harness.checks.file_formatting import FileFormatting
from codex_harness.checks.projects.project_policy import ProjectPolicy
from codex_harness.checks.snapshots.snapshot_store import SnapshotStore
from codex_harness.hooks.regression_report import RegressionReport


class FormatterSmoke:
    ANALYZER_ORCHESTRATOR = AnalyzerOrchestrator
    CONFIGURATION_LOADER = ConfigurationLoader
    FILE_FORMATTING = FileFormatting
    PROJECT_POLICY = ProjectPolicy
    REGRESSION_REPORT = RegressionReport
    SNAPSHOT_STORE = SnapshotStore

    def __init__(self, directory: Path, frontend: Path) -> None:
        self.directory = directory
        self.frontend = frontend
        self.loader = self.CONFIGURATION_LOADER(CONFIG_PATH)

    def run(self) -> None:
        shared = HARNESS_ROOT / "tools/frontend"
        shared.mkdir(parents=True)
        shutil.copytree(
            self.frontend / "node_modules/prettier", shared / "node_modules/prettier"
        )
        self.black()
        self.prettier()
        print(
            "Native Black/Prettier formatting, CRLF, preview and guarded writes passed"
        )

    def black(self) -> None:
        root = self.project("python", '["python"]', '["black"]')
        path = root / "example [пример].py"
        formatter = self.FILE_FORMATTING(root)
        for content in (
            b"answer=42\n",
            b"answer=42\r\n",
            b"\xef\xbb\xbfanswer=42\n",
            b"# coding: latin-1\nanswer='caf\xc3\xa9'\n",
        ):
            path.write_bytes(content)
            expected = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "black",
                    "--quiet",
                    "--stdin-filename",
                    str(path),
                    "-",
                ],
                input=content,
                cwd=root,
                capture_output=True,
                check=True,
                timeout=15,
            ).stdout
            plan = formatter.preview([path])
            assert path.read_bytes() == content
            assert plan.edits[0].formatted == expected
            formatter.apply(plan)
            assert path.read_bytes() == expected
            assert not formatter.preview([path]).edits[0].changed
        if os.name != "nt":
            path.chmod(0o750)
            path.write_bytes(b"answer=42\n")
            formatter.apply(formatter.preview([path]))
            assert stat.S_IMODE(path.stat().st_mode) == 0o750
        self.guarded_writes(formatter, path)
        invalid = root / "invalid.py"
        invalid.write_text("def broken(:\n")
        self.rejected_preview(formatter, [path, invalid], RuntimeError)
        config = root / "pyproject.toml"
        config.write_text('[tool.black]\nforce-exclude = "example"\n')
        self.approve(root)
        assert formatter.preview([path]).skipped == (path,)

    def prettier(self) -> None:
        root = self.project(
            "frontend", '["javascript", "typescript", "vue"]', '["prettier"]'
        )
        formatter = self.FILE_FORMATTING(root)
        sources = {
            "report.json": '{"answer":42,"items":[1,2]}',
            "generated-evidence.json": '{"source":"synthetic","items":[1,2]}',
            "metrics-report.json": '{"source":"synthetic","items":[1,2]}',
            "build-report.json": '{"source":"synthetic","items":[1,2]}',
            "analysis-report.json": '{"source":"synthetic","items":[1,2]}',
            "report.jsonc": '{"answer":42}',
            "report.yaml": "answer:    42\n",
            "report.yml": "answer:    42\n",
            "report.md": "# Heading\n\n-   answer\n",
            "report.css": "a{color:red}",
            "report.scss": "$x:red;a{color:$x}",
            "report.less": "@x:red;a{color:@x}",
            "report.html": "<main><p>Answer</p></main>",
            "report.js": "export const answer={value:42}",
            "report.ts": "export const answer:number=42",
            "report.vue": "<template><div>Answer</div></template>",
        }
        paths = []
        for name, content in sources.items():
            path = root / name
            path.write_text(content)
            paths.append(path)
        before = {path: path.read_bytes() for path in paths}
        plan = formatter.preview(paths)
        assert {path: path.read_bytes() for path in paths} == before
        assert len(plan.edits) == len(paths)
        formatter.apply(plan)
        assert json.loads((root / "report.json").read_bytes()) == {
            "answer": 42,
            "items": [1, 2],
        }
        assert not any(edit.changed for edit in formatter.preview(paths).edits)
        self.checked(root, paths)
        path = root / "report.json"
        self.cli(root, path)
        self.crlf(root, path)
        self.ignores(root, path)
        for name in ("AGENTS.md", "AGENTS.override.md"):
            instructions = root / name
            instructions.write_text("# User instructions\n\n-   Keep my conventions\n")
            self.rejected_preview(formatter, [path, instructions], ValueError)
        invalid = root / "invalid.json"
        invalid.write_text('{"broken":')
        self.rejected_preview(formatter, [path, invalid], RuntimeError)

    def cli(self, root: Path, path: Path) -> None:
        path.write_text('{"answer":42}')
        before = path.read_bytes()
        command = [
            sys.executable,
            "-c",
            "from codex_harness.cli import main; raise SystemExit(main())",
            "format",
            "--cwd",
            str(root),
        ]
        preview = subprocess.run(
            [*command, "--", path.name], capture_output=True, check=True, timeout=30
        )
        assert b"--- report.json" in preview.stdout
        assert path.read_bytes() == before
        result = subprocess.run(
            [*command, "--write", "--", path.name],
            capture_output=True,
            check=True,
            timeout=30,
        )
        assert b"Formatted: report.json" in result.stdout
        self.checked(root, [path])

    def crlf(self, root: Path, path: Path) -> None:
        (root / ".prettierrc.json").write_text('{"endOfLine":"crlf"}')
        self.approve(root)
        path.write_bytes(b'{"answer":42}\r\n')
        formatter = self.FILE_FORMATTING(root)
        formatter.apply(formatter.preview([path]))
        assert path.read_bytes().endswith(b"\r\n")
        assert not formatter.preview([path]).edits[0].changed
        self.checked(root, [path])
        store = self.SNAPSHOT_STORE()
        snapshot = store.capture([path], root, "crlf")
        assert snapshot.files[str(path)]["content"] == path.read_bytes().decode()
        store.verify_unchanged(snapshot, "formatting smoke")

    def ignores(self, root: Path, path: Path) -> None:
        path.write_text('{"answer":42}')
        settings = self.loader.load_for(root, HARNESS_ROOT, read_only=True)
        engine = self.ANALYZER_ORCHESTRATOR(
            settings, (cls() for cls in BUILTIN_ANALYZERS)
        )
        findings = engine.analyze_files([path])
        assert any(item.code == "PRETTIER_FORMAT" for item in findings)
        report = self.REGRESSION_REPORT()
        assert "codex-harness format" in report.render(findings, [])
        for name in (".gitignore", ".prettierignore"):
            policy = self.PROJECT_POLICY(root, HARNESS_ROOT)
            previous = policy.verify(policy.load())
            approval = policy.parser.approval_path(HARNESS_ROOT)
            approved = approval.read_bytes()
            ignore = root / name
            ignore.write_text(path.name + "\n")
            if name == ".prettierignore":
                self.approve(root)
            settings = self.loader.load_for(root, HARNESS_ROOT, read_only=True)
            assert settings.policy_identity != previous
            if name == ".gitignore":
                assert approval.read_bytes() == approved
            assert self.FILE_FORMATTING(root).preview([path]).skipped == (path,)
            engine = self.ANALYZER_ORCHESTRATOR(
                settings, (cls() for cls in BUILTIN_ANALYZERS)
            )
            assert engine.analyze_files([path]) == []
            ignore.unlink()
            if name == ".prettierignore":
                self.approve(root)
            settings = self.loader.load_for(root, HARNESS_ROOT, read_only=True)
            engine = self.ANALYZER_ORCHESTRATOR(
                settings, (cls() for cls in BUILTIN_ANALYZERS)
            )
            assert any(
                item.code == "PRETTIER_FORMAT" for item in engine.analyze_files([path])
            )

    def guarded_writes(self, formatter: FileFormatting, path: Path) -> None:
        plan = formatter.preview([path])
        path.write_text("answer = 99\n")
        try:
            formatter.apply(plan)
        except ValueError:
            assert path.read_text() == "answer = 99\n"
        else:
            raise AssertionError("Concurrent edit was overwritten")
        plan = formatter.preview([path])
        configuration = path.parent / ".codex/harness.toml"
        previous = configuration.read_bytes()
        configuration.write_bytes(previous + b"file_timeout=31\n")
        try:
            formatter.apply(plan)
        except ValueError:
            assert path.read_text() == "answer = 99\n"
        else:
            raise AssertionError("Changed configuration was not rejected")
        configuration.write_bytes(previous)
        outside = self.directory / "outside.py"
        outside.write_text("answer=42\n")
        self.rejected_preview(formatter, [outside], ValueError)
        if os.name != "nt":
            link = path.parent / "link.py"
            link.symlink_to(path)
            self.rejected_preview(formatter, [link], ValueError)

    def rejected_preview(
        self, formatter: FileFormatting, paths: list[Path], error: type[Exception]
    ) -> None:
        before = {path: path.read_bytes() for path in paths}
        try:
            formatter.preview(paths)
        except error:
            assert {path: path.read_bytes() for path in paths} == before
        else:
            raise AssertionError("Invalid formatting request was accepted")

    def checked(self, root: Path, paths: list[Path]) -> None:
        settings = self.loader.load_for(root, HARNESS_ROOT, read_only=True)
        engine = self.ANALYZER_ORCHESTRATOR(
            settings, (cls() for cls in BUILTIN_ANALYZERS)
        )
        assert engine.analyze_files(paths) == []

    def project(self, name: str, languages: str, analyzers: str) -> Path:
        root = self.directory / name
        (root / ".codex").mkdir(parents=True)
        (root / ".codex/harness.toml").write_text(
            f"schema_version=1\nlanguages={languages}\nanalyzers={analyzers}\n"
        )
        self.approve(root)
        return root

    def approve(self, root: Path) -> None:
        policy = self.PROJECT_POLICY(root, HARNESS_ROOT)
        policy.approve(policy.identity(policy.load()))


if __name__ == "__main__":
    home = Path(sys.argv[2]).resolve()
    assert home.is_relative_to(Path(tempfile.gettempdir()).resolve())
    assert HARNESS_ROOT.resolve() == home / ".codex/harness"
    with tempfile.TemporaryDirectory(prefix="harness-formatters-") as temporary:
        smoke = FormatterSmoke(Path(temporary), Path(sys.argv[1]).resolve())
        smoke.run()
