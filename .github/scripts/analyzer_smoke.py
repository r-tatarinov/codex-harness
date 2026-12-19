import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import BinaryIO
from unittest.mock import Mock, patch

from codex_harness.checks.analyzers.analyzer_adapter import AnalyzerAdapter
from codex_harness.checks.analyzers.analyzer_orchestrator import AnalyzerOrchestrator
from codex_harness.checks.analyzers.analyzer_process import AnalyzerProcess
from codex_harness.checks.analyzers.black.black_adapter import BlackAdapter
from codex_harness.checks.analyzers.formatting_cache import FormattingCache
from codex_harness.checks.analyzers.process_slots import ProcessSlots
from codex_harness.checks.analyzers.pylint.pylint_adapter import PylintAdapter
from codex_harness.checks.analyzers.registry import BUILTIN_ANALYZERS
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.analyzers.tool_finding import ToolFinding
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.default_regression_policy import DefaultRegressionPolicy
from codex_harness.checks.projects.analysis_context import AnalysisContext
from codex_harness.checks.projects.project_files import ProjectFiles
from codex_harness.checks.projects.project_settings import ProjectSettings
from codex_harness.hooks.hook_status import HookStatus
from codex_harness.hooks.request_gate import RequestGate
from codex_harness.hooks.retries.retry_store import RetryStore


class AnalyzerSmoke:
    ANALYSIS_CONTEXT = AnalysisContext
    ANALYZER_ORCHESTRATOR = AnalyzerOrchestrator
    ANALYZER_PROCESS = AnalyzerProcess
    BLACK_ADAPTER = BlackAdapter
    CONFIGURATION_LOADER = ConfigurationLoader
    DEFAULT_REGRESSION_POLICY = DefaultRegressionPolicy
    FORMATTING_CACHE = FormattingCache
    PROCESS_SLOTS = ProcessSlots
    PROJECT_FILES = ProjectFiles
    PYLINT_ADAPTER = PylintAdapter
    REQUEST_GATE = RequestGate
    RETRY_STORE = RetryStore

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.settings = self.CONFIGURATION_LOADER(self.root / "quality.toml").load()

    def run(self) -> None:
        self.configuration_context()
        self.request_results()
        self.formatting_cache()
        self.adapter_contract()
        self.black_project()
        self.pylint_project()
        self.cache_identity()
        self.cached_context_changes()
        self.black_user_config()
        self.cache_storage()
        self.storage_alias()
        self.prettier_cache_context()
        self.delayed_input()
        self.process_timeout()
        self.process_exit()
        self.process_admission()
        self.pooled_admission()
        self.common_adapters()
        print(
            "Analyzer cache, invalidation, bounded batches and process cleanup passed"
        )

    def configuration_context(self) -> None:
        root = self.root / "configuration-project"
        root.mkdir()
        project = ProjectSettings(root=str(root), analyzers=("ruff",))
        settings = replace(
            self.settings,
            tools={
                name: replace(tool, enabled=name == "ruff")
                for name, tool in self.settings.tools.items()
            },
        )
        context = self.ANALYSIS_CONTEXT(settings)
        directory = self.root / "user-config/mypy"
        directory.mkdir(parents=True)
        config = directory / "config"
        data = b"[mypy]\nplugins=custom_plugin\n"
        config.write_bytes(data)
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(directory.parent)}):
            assert (
                next(path for path in context._inputs(project) if path == config)
                == config
            )
        assert context.safety.reusable(config, data)
        mypy = replace(
            settings,
            tools={
                name: replace(tool, enabled=name == "mypy")
                for name, tool in settings.tools.items()
            },
        )
        active = self.ANALYSIS_CONTEXT(mypy)
        assert not active.safety.reusable(config, data)
        assert context.safety.reusable(
            root / ".pylintrc", b"[MAIN]\nload-plugins=custom_plugin\n"
        )
        assert context.safety.reusable(root / "setup.cfg", data)

    def request_results(self) -> None:
        root = self.root / "request-project"
        root.mkdir()
        source = root / "main.py"
        source.write_text("value = 1\n")
        project = ProjectSettings(
            root=str(root), analyzers=("ruff", "flake8", "pylint", "black", "mypy")
        )
        settings = replace(
            self.settings,
            tools={
                name: replace(
                    tool, enabled=name in project.analyzers, timeout_seconds=30
                )
                for name, tool in self.settings.tools.items()
            },
            project=project,
            policy_identity="approved-policy",
        )
        engine = self.ANALYZER_ORCHESTRATOR(
            settings,
            (
                adapter()
                for adapter in BUILTIN_ANALYZERS
                if adapter.name in project.analyzers
            ),
            project=True,
        )
        store = self.RETRY_STORE(self.root / "request-state", {})
        gate = self.REQUEST_GATE(
            settings, store, engine, self.DEFAULT_REGRESSION_POLICY()
        )
        gate._results.directory = self.root / "request-cache"
        event = {"cwd": str(root), "session_id": "ci", "turn_id": "first"}
        with patch.object(engine, "analyze_files", wraps=engine.analyze_files) as run:
            assert gate.execute(event, "UserPromptSubmit").status == HookStatus.PREPARED
            assert run.call_count == 1
            assert list(gate._results.directory.glob("*.json"))
            baseline = (store.scope(event).path / "request.json").read_bytes()
            assert gate.execute(event, "Stop").status == HookStatus.PASS
            second = event | {"turn_id": "second"}
            assert (
                gate.execute(second, "UserPromptSubmit").status == HookStatus.PREPARED
            )
            assert run.call_count == 1
            source.write_text("import os\n")
            assert gate.execute(second, "Stop").status == HookStatus.CHECK_FAILED
            assert run.call_count == 2
            assert (store.scope(event).path / "request.json").read_bytes() == baseline
            third = event | {"turn_id": "third"}
            assert gate.execute(third, "UserPromptSubmit").status == HookStatus.PREPARED
            assert run.call_count == 2
            self._invalidate_request(gate, engine, store, project)
        files = self.PROJECT_FILES(project, frozenset({".py"}))
        _, fingerprint = files.snapshot()
        key = gate._results.context.identity(project, fingerprint)
        assert key is not None
        for record in gate._results.directory.glob("*.json"):
            record.write_text("{")
        assert gate._results.lookup(key, files.inputs()) is None
        context = self.ANALYSIS_CONTEXT(settings)
        pyproject = root / "pyproject.toml"
        for text in (
            '[tool.mypy]\n"plugins" = ["custom_plugin"]\n',
            '[tool.ruff]\nextend = "../ruff.toml"\n',
            '[tool.pylint.main]\ninit_hook = "print(1)"\n',
        ):
            pyproject.write_text(text)
            assert context.identity(project, fingerprint) is None
        pyproject.unlink()
        root.joinpath(".pylintrc").write_text(
            "[MAIN]\nload-plugins=pylint.extensions.docparams\n"
        )
        assert context.identity(project, fingerprint) is None
        print(
            "Cross-turn reuse, immutable baselines, regressions and invalidation passed"
        )

    def _invalidate_request(
        self,
        gate: RequestGate,
        engine: AnalyzerOrchestrator,
        store: RetryStore,
        project: ProjectSettings,
    ) -> None:
        files = self.PROJECT_FILES(project, frozenset({".py"}))
        paths, fingerprint = files.snapshot()
        original = gate._results.context.identity(project, fingerprint)
        assert original is not None
        config = project.path / "pyproject.toml"
        config.write_text("[tool.ruff]\nline-length=100\n")
        assert gate._results.context.identity(project, fingerprint) != original
        config.unlink()
        with patch.dict(os.environ, {"MYPYPATH": "/changed/environment"}):
            assert gate._results.context.identity(project, fingerprint) != original
        event = {"cwd": str(project.path), "session_id": "ci", "turn_id": "unavailable"}
        source = project.path / "main.py"
        source.write_text("value = 42\n")
        existing = set(gate._results.directory.glob("*.json"))
        with patch.object(
            engine._analyzers[0][0], "analyze", side_effect=TimeoutError("unavailable")
        ):
            assert (
                gate.execute(event, "UserPromptSubmit").status
                == HookStatus.CHECK_UNAVAILABLE
            )
        assert set(gate._results.directory.glob("*.json")) == existing
        assert gate.execute(event, "Stop").status == HookStatus.CHECK_UNAVAILABLE
        assert store.scope(event).load().consecutive_failed_attempts == 0
        assert paths == files.inputs()
        self._request_dependencies(gate, project, fingerprint)

    def _request_dependencies(
        self, gate: RequestGate, project: ProjectSettings, fingerprint: str
    ) -> None:
        context = gate._results.context
        generated = project.path / "build"
        generated.mkdir()
        original = context.identity(project, fingerprint)
        imported = generated / "dependency.py"
        imported.write_text("value = 1\n")
        assert context.identity(project, fingerprint) != original
        imported.unlink()
        report = project.path / "report.json"
        report.write_text('{"generated":true}')
        assert context.identity(project, fingerprint) == original
        dependency = self.root / "dependency.py"
        dependency.write_text("value = 1\n")
        info = dependency.stat()
        with patch.object(context, "_inputs", return_value=(dependency,)):
            before = context.identity(project, fingerprint)
            dependency.write_text("value = 2\n")
            os.utime(dependency, ns=(info.st_atime_ns, info.st_mtime_ns))
            assert context.identity(project, fingerprint) != before
            with patch.object(context, "BYTE_LIMIT", 1):
                assert context.identity(project, fingerprint) is None
        if os.name == "nt":
            return
        local = project.path / "target.py"
        local.write_text("value = 1\n")
        linked = project.path / "linked.py"
        linked.symlink_to(local)
        before = context.identity(project, fingerprint)
        local.write_text("value = 3\n")
        assert context.identity(project, fingerprint) != before
        linked.unlink()
        linked.symlink_to(dependency)
        assert context.identity(project, fingerprint) is None
        directory = project.path / "linked-directory"
        directory.symlink_to(self.root, target_is_directory=True)
        assert context.identity(project, fingerprint) is None
        directory.unlink()
        linked.unlink()

    def formatting_cache(self) -> None:
        source = self.root / "sample.py"
        source.write_text("answer=42\n", encoding="utf-8")
        document = SourceDocument(source, source.read_text(), self.root)
        config = replace(
            self.settings.tools["black"], timeout_seconds=30, use_project_config=False
        )
        adapter = self.BLACK_ADAPTER()
        adapter.cache.directory = self.root / "cache"
        first = adapter.analyze((document,), config, baseline=False, project=True)
        assert any(item.code == "BLACK_FORMAT" for item in first)
        with patch.object(
            adapter,
            "PROCESS",
            side_effect=AssertionError("Unchanged source reanalyzed"),
        ):
            assert (
                adapter.analyze((document,), config, baseline=False, project=True)
                == first
            )
        source.write_text("answer = 42\n", encoding="utf-8")
        clean = SourceDocument(source, source.read_text(), self.root)
        assert adapter.analyze((clean,), config, baseline=False, project=True) == []
        for file in adapter.cache.directory.glob("*.json"):
            file.write_text("{", encoding="utf-8")
        assert adapter.analyze((clean,), config, baseline=False, project=True) == []
        configured = replace(config, use_project_config=True)
        pyproject = self.root / "pyproject.toml"
        pyproject.write_text("[tool.black]\nline-length=88\n", encoding="utf-8")
        one = adapter.cache.context(clean, configured, "Black version 1")
        pyproject.write_text("[tool.black]\nline-length=100\n", encoding="utf-8")
        assert adapter.cache.context(clean, configured, "Black version 1") != one
        assert adapter.cache.context(clean, configured, "Black version 2") != one
        adapter.cache.LIMIT = 1
        adapter.cache.trim()
        assert not list(adapter.cache.directory.glob("*.json"))
        orchestrator = self.ANALYZER_ORCHESTRATOR(
            self.settings, (cls() for cls in BUILTIN_ANALYZERS)
        )
        groups = list(orchestrator._groups((clean for _ in range(300)), 128))
        assert list(map(len, groups)) == [128, 128, 44]

    def adapter_contract(self) -> None:
        adapter = Mock(spec=AnalyzerAdapter)
        adapter.name = "black"
        adapter.suffixes = frozenset({".py"})
        adapter.project_suffixes = adapter.suffixes
        adapter.project_only = False
        adapter.project_priority = 0
        adapter.analyze.return_value = []
        settings = replace(
            self.settings,
            tools={"black": replace(self.settings.tools["black"], enabled=True)},
        )
        documents = tuple(
            SourceDocument(self.root / f"legacy{index}.py", "", self.root)
            for index in range(300)
        )
        orchestrator = self.ANALYZER_ORCHESTRATOR(settings, (adapter,), project=True)
        assert orchestrator.analyze_documents(documents) == []
        adapter.analyze.assert_called_once()
        assert adapter.analyze.call_args.args[0] == documents

    def black_project(self) -> None:
        first = self.root / "one.py"
        second = self.root / "format [пример].py"
        first.write_text("one = 42\n", encoding="utf-8")
        second.write_text("two=43\n", encoding="utf-8")
        adapter = self.BLACK_ADAPTER()
        adapter.cache.directory = self.root / "project-cache"
        config = replace(
            self.settings.tools["black"], timeout_seconds=30, use_project_config=False
        )
        documents = tuple(
            SourceDocument(path, path.read_text(encoding="utf-8"), self.root)
            for path in (first, second)
        )
        findings = adapter.analyze(documents, config, baseline=False, project=True)
        assert [item.path for item in findings] == [str(second)]
        first.write_text("def wrong(:\n", encoding="utf-8")
        documents = tuple(
            SourceDocument(path, path.read_text(encoding="utf-8"), self.root)
            for path in (first, second)
        )
        findings = adapter.analyze(documents, config, baseline=False, project=True)
        assert [item.code for item in findings] == ["SyntaxError", "BLACK_FORMAT"]
        first.write_text("one = 42\n", encoding="utf-8")
        pyproject = self.root / "pyproject.toml"
        pyproject.write_text(
            "[tool.black]\nforce-exclude = 'format'\n", encoding="utf-8"
        )
        documents = tuple(
            SourceDocument(path, path.read_text(encoding="utf-8"), self.root)
            for path in (first, second)
        )
        findings = adapter.analyze(
            documents,
            replace(config, use_project_config=True),
            baseline=False,
            project=True,
        )
        assert findings == []

    def pylint_project(self) -> None:
        directory = self.root / "python_package"
        directory.mkdir()
        initializer = directory / "__init__.py"
        initializer.touch()
        body = (
            "import os\n\n"
            "def compute(seed):\n"
            "    first = seed + 1\n"
            "    second = first * 2\n"
            "    third = second - 3\n"
            "    fourth = third / 4\n"
            "    fifth = fourth + 5\n"
            "    return fifth\n"
        )
        paths = (
            initializer,
            directory / "one.py",
            directory / "two.py",
            *(directory / f"worker{index}.py" for index in range(5)),
            directory / "literal [пример].py",
        )
        for index, path in enumerate(paths[1:]):
            source = body.replace("\n", "\r\n") if index % 2 else body
            path.write_bytes(source.encode("utf-8"))
        excluded = directory / "excluded.py"
        excluded.write_text("import sys\n", encoding="utf-8")
        documents = tuple(
            SourceDocument(path, path.read_bytes().decode("utf-8"), self.root)
            for path in paths
        )
        config = replace(
            self.settings.tools["pylint"], timeout_seconds=30, use_project_config=False
        )
        adapter = self.PYLINT_ADAPTER()
        findings = adapter.analyze(documents, config, baseline=False, project=True)
        assert sum(item.code == "W0611" for item in findings) == len(paths) - 1
        assert all(item.path != str(excluded) for item in findings)
        native = adapter.analyze(documents, config, baseline=False)
        assert sorted(item.display() for item in findings) == sorted(
            item.display() for item in native
        )
        reversed_findings = adapter.analyze(
            documents[::-1], config, baseline=False, project=True
        )
        assert sorted(item.display() for item in findings) == sorted(
            item.display() for item in reversed_findings
        )
        virtual = tuple(
            replace(document, source="answer = 42\n") for document in documents
        )
        findings = adapter.analyze(virtual, config, baseline=True, project=True)
        assert not any(item.code == "W0611" for item in findings)
        rcfile = self.root / ".pylintrc"
        rcfile.write_text("[MAIN]\nload-plugins=pylint.extensions.docparams\n")
        configured = replace(config, use_project_config=True)
        project = adapter.analyze(documents, configured, baseline=False, project=True)
        native = adapter.analyze(documents, configured, baseline=False)
        assert sorted(item.display() for item in project) == sorted(
            item.display() for item in native
        )
        rcfile.unlink()

    def cache_identity(self) -> None:
        source = self.root / "identity.py"
        source.write_text("answer=42\n", encoding="utf-8")
        document = SourceDocument(source, source.read_text(), self.root)
        config = replace(self.settings.tools["black"], timeout_seconds=30)
        adapter = self.BLACK_ADAPTER()
        adapter.cache.directory = self.root / "identity-cache"
        with (
            patch.object(adapter, "_runtime", side_effect=("before", "after")),
            patch.object(adapter, "_check_files", wraps=adapter._check_files) as run,
        ):
            findings = adapter.analyze((document,), config, baseline=False)
            assert run.call_count == 2
            assert findings[0].code == "BLACK_FORMAT"
        assert not list(adapter.cache.directory.glob("*.json"))
        with (
            patch.object(adapter.cache, "context", side_effect=("before", "after")),
            patch.object(adapter, "_check_files", wraps=adapter._check_files) as run,
        ):
            findings = adapter.analyze((document,), config, baseline=False)
            assert run.call_count == 2
            assert findings[0].code == "BLACK_FORMAT"
        assert not list(adapter.cache.directory.glob("*.json"))

    def cache_storage(self) -> None:
        if os.name == "nt":
            return
        outside = self.root / "unrelated"
        outside.mkdir()
        record = outside / ("a" * 64 + ".json")
        record.write_text("[]")
        adapter = self.BLACK_ADAPTER()
        cache = adapter.cache
        cache.directory = self.root / "linked-cache"
        cache.directory.symlink_to(outside, target_is_directory=True)
        cache.LIMIT = 1
        cache.trim()
        assert record.read_text() == "[]"
        assert cache.read("a" * 64) is None
        fifo = outside / ("b" * 64 + ".json")
        os.mkfifo(fifo)
        cache.directory = outside
        assert cache.read("b" * 64) is None
        fifo.unlink()
        harness = self.root / "linked-harness"
        (harness / "cache").mkdir(parents=True)
        (harness / "cache/formatting").symlink_to(outside, target_is_directory=True)
        with patch(
            "codex_harness.checks.analyzers.formatting_cache.HARNESS_ROOT", harness
        ):
            cache = self.FORMATTING_CACHE()
            cache.LIMIT = 1
            cache.trim()
            cache.write("a" * 64, [])
            assert cache.read("a" * 64) is None
            assert record.read_text() == "[]"

    def cached_context_changes(self) -> None:
        directories = (self.root / "cached", self.root / "pending")
        for directory in directories:
            directory.mkdir()
            (directory / "pyproject.toml").write_text("[tool.black]\nline-length=88\n")
        documents = tuple(
            SourceDocument(directory / "main.py", "answer = 42\n", self.root)
            for directory in directories
        )
        config = replace(self.settings.tools["black"], use_project_config=True)
        cache = self.FORMATTING_CACHE()
        cache.directory = self.root / "changing-cache"
        cache.analyze((documents[0],), config, lambda: "runtime", lambda selected: [])
        calls: list[tuple[SourceDocument, ...]] = []

        def execute(selected: tuple[SourceDocument, ...]) -> list[ToolFinding]:
            calls.append(selected)
            (directories[0] / "pyproject.toml").write_text(
                "[tool.black]\nline-length=100\n"
            )
            return []

        cache.analyze(documents, config, lambda: "runtime", execute)
        assert calls == [(documents[1],), documents]
        cache.analyze((documents[0],), config, lambda: "before", lambda selected: [])
        calls.clear()
        identities = iter(("before", "after"))
        cache.analyze((documents[0],), config, lambda: next(identities), execute)
        assert calls == [(documents[0],)]

    def black_user_config(self) -> None:
        home = self.root / "black-home"
        directory = home / ".config"
        directory.mkdir(parents=True)
        document = SourceDocument(self.root / "sample.py", "answer = 42\n", self.root)
        cache = self.FORMATTING_CACHE()
        config = replace(self.settings.tools["black"], use_project_config=True)
        environment = {
            "HOME": str(home),
            "USERPROFILE": str(home),
            "XDG_CONFIG_HOME": "~/.config",
        }
        with patch.dict(os.environ, environment):
            original = cache.context(document, config, "runtime")
            (directory / "black").write_text("line-length = 100\n")
            assert cache.context(document, config, "runtime") != original

    def prettier_cache_context(self) -> None:
        directory = self.root / "prettier"
        directory.mkdir()
        document = SourceDocument(
            directory / "main.js", "let answer = 42;\n", directory
        )
        cache = self.FORMATTING_CACHE()
        config = replace(self.settings.tools["black"], name="prettier")
        assert cache.context(document, config, "runtime") is not None
        package = directory / "package.json"
        package.write_text('{"prettier": "shared-config"}')
        assert cache.context(document, config, "runtime") is None
        package.unlink()
        (directory / "package.yaml").write_text("prettier: shared-config")
        assert cache.context(document, config, "runtime") is None

    def storage_alias(self) -> None:
        if os.name == "nt":
            return
        directory = self.root / "storage"
        directory.mkdir()
        alias = self.root / "storage-alias"
        alias.symlink_to(directory, target_is_directory=True)
        with patch("codex_harness.checks.analyzers.process_slots.HARNESS_ROOT", alias):
            slots = self.PROCESS_SLOTS()
            assert slots.directory == directory / "processes"
            with slots.held(time.monotonic() + 1):
                assert slots.directory.is_dir()
        with patch(
            "codex_harness.checks.analyzers.formatting_cache.HARNESS_ROOT", alias
        ):
            cache = self.FORMATTING_CACHE()
            assert cache.directory == directory / "cache" / "formatting"

    def delayed_input(self) -> None:
        process = self.ANALYZER_PROCESS()
        command = "import hashlib,sys,time; time.sleep(0.6); data=sys.stdin.buffer.read(); print(hashlib.sha256(data).hexdigest())"
        payload = "данные\r\n" * 200000
        result = process.run([sys.executable, "-c", command], payload, self.root, 5)
        assert result.returncode == 0
        assert result.stdout.strip() == hashlib.sha256(payload.encode()).hexdigest()
        command = "import sys; sys.stdout.buffer.write('one\\r\\n二\\rthree\\n'.encode('utf-8'))"
        result = process.run([sys.executable, "-c", command], None, self.root, 5)
        assert result.stdout == "one\n二\nthree\n"

    def process_timeout(self) -> None:
        process = self.ANALYZER_PROCESS()
        marker = self.root / "descendant.txt"
        command = "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c',sys.argv[1]]); time.sleep(20)"
        payload = f"import pathlib,time; time.sleep(2); pathlib.Path({str(marker)!r}).write_text('orphan')"
        start = time.monotonic()
        try:
            process.run([sys.executable, "-c", command, payload], None, self.root, 0.5)
        except subprocess.TimeoutExpired:
            pass
        else:
            raise AssertionError("A hung process was not stopped")
        assert time.monotonic() - start < 3
        time.sleep(2)
        assert not marker.exists()

    def process_exit(self) -> None:
        if os.name == "nt":
            return
        process = self.ANALYZER_PROCESS()
        marker = self.root / "orphan-after-exit.txt"
        command = "import subprocess,sys; subprocess.Popen([sys.executable,'-c',sys.argv[1]]); sys.exit(int(sys.argv[2]))"
        payload = f"import pathlib,time; time.sleep(1); pathlib.Path({str(marker)!r}).write_text('orphan')"
        read = process._read

        def slow_read(stream: BinaryIO) -> str:
            time.sleep(0.7)
            return read(stream)

        with patch.object(process, "_read", side_effect=slow_read):
            for status in (0, 1):
                result = process.run(
                    [sys.executable, "-c", command, payload, str(status)],
                    None,
                    self.root,
                    5,
                )
                assert result.returncode == status
                assert not marker.exists()

    def process_admission(self) -> None:
        process = self.ANALYZER_PROCESS()
        process.slots.directory = self.root / "slots"
        command = "import json,time; start=time.monotonic(); time.sleep(0.3); print(json.dumps([start,time.monotonic()]))"
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [
                pool.submit(
                    process.run, [sys.executable, "-c", command], None, self.root, 5
                )
                for _ in range(3)
            ]
            intervals = [json.loads(job.result().stdout) for job in jobs]
        assert (
            max(
                sum(start <= moment < end for start, end in intervals)
                for moment, _ in intervals
            )
            <= 2
        )
        flood = "import sys; sys.stdout.buffer.write(b'x'*(65*1024*1024))"
        try:
            process.run([sys.executable, "-c", flood], None, self.root, 5)
        except RuntimeError as error:
            assert "output exceeded" in str(error)
        else:
            raise AssertionError("Oversized analyzer output was accepted")

    def pooled_admission(self) -> None:
        ordinary = self.ANALYZER_PROCESS()
        pooled = self.ANALYZER_PROCESS(pooled=True)
        ordinary.slots.directory = self.root / "pooled-slots"
        pooled.slots.directory = ordinary.slots.directory
        command = "import json,time; start=time.monotonic(); time.sleep(0.3); print(json.dumps([start,time.monotonic()]))"
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [
                pool.submit(
                    process.run, [sys.executable, "-c", command], None, self.root, 5
                )
                for process in (pooled, ordinary, pooled)
            ]
            first, ordinary_result, last = (
                json.loads(job.result().stdout) for job in jobs
            )
        assert first[1] <= last[0] or last[1] <= first[0]
        assert any(
            start < ordinary_result[1] and end > ordinary_result[0]
            for start, end in (first, last)
        )

    def common_adapters(self) -> None:
        source = self.root / "clean.py"
        source.write_bytes(b"answer = 42\r\n")
        doc = SourceDocument(source, source.read_bytes().decode(), self.root)
        for cls in BUILTIN_ANALYZERS:
            if cls.name not in {"ruff", "flake8", "black", "pylint", "mypy"}:
                continue
            config = replace(
                self.settings.tools[cls.name],
                use_project_config=False,
                timeout_seconds=30,
            )
            adapter = cls()
            for project in (False, True):
                findings = adapter.analyze(
                    (doc,), config, baseline=False, project=project
                )
                assert isinstance(findings, list)
                assert all(item.tool == cls.name for item in findings)
        print("All five Python adapters: file and project execution verified")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="harness-analyzers-") as directory:
        smoke = AnalyzerSmoke(Path(directory))
        smoke.run()
