import hashlib
import json
import os
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from codex_harness import __version__
from codex_harness.checks.config.paths import HARNESS_ROOT
from codex_harness.checks.config.tool_config import ToolConfig

from .finding_cache import FindingCache
from .source_document import SourceDocument
from .tool_finding import ToolFinding


class FormattingCache(FindingCache):
    VERSION = __version__ + ":3"
    CONFIGURATIONS = frozenset(
        {
            "pyproject.toml",
            ".editorconfig",
            ".prettierignore",
            ".gitignore",
            "package.json",
            "package.yaml",
            ".prettierrc",
            ".prettierrc.json",
            ".prettierrc.yml",
            ".prettierrc.yaml",
            ".prettierrc.toml",
            ".prettierrc.json5",
        }
    )

    def __init__(self) -> None:
        super().__init__(HARNESS_ROOT.resolve() / "cache" / "formatting")

    def analyze(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        runtime: Callable[[], str | None],
        execute: Callable[[tuple[SourceDocument, ...]], list[ToolFinding]],
    ) -> list[ToolFinding]:
        if len({document.path for document in documents}) != len(documents):
            return execute(documents)
        identity = runtime()
        if identity is None:
            return execute(documents)
        parents: dict[tuple[Path, str, bool], tuple[str, ...] | None] = {}
        result: list[ToolFinding] = []
        pending: list[SourceDocument] = []
        keys: dict[str, tuple[str, str]] = {}
        for document in documents:
            context = self.context(document, config, identity, parents)
            key = self.key(document, context) if context is not None else None
            if key is not None and context is not None:
                keys[str(document.path)] = (key, context)
            cached = self.read(key) if key else None
            if cached is not None and all(
                item.path == str(document.path) and item.tool == config.name
                for item in cached
            ):
                result.extend(cached)
                continue
            pending.append(document)
        uncached = tuple(pending)
        findings = execute(uncached) if uncached else []
        if runtime() != identity or not self._unchanged(
            documents, config, identity, keys
        ):
            return execute(documents)
        if uncached:
            self._store(uncached, keys, findings)
        order = {str(document.path): index for index, document in enumerate(documents)}
        return sorted([*result, *findings], key=lambda item: order[item.path])

    def _unchanged(
        self,
        documents: tuple[SourceDocument, ...],
        config: ToolConfig,
        runtime: str,
        keys: dict[str, tuple[str, str]],
    ) -> bool:
        parents: dict[tuple[Path, str, bool], tuple[str, ...] | None] = {}
        for document in documents:
            path = str(document.path)
            if path not in keys:
                continue
            _, context = keys[path]
            if self.context(document, config, runtime, parents) != context:
                return False
        return True

    def _store(
        self,
        documents: tuple[SourceDocument, ...],
        keys: dict[str, tuple[str, str]],
        findings: list[ToolFinding],
    ) -> None:
        grouped: dict[str, list[ToolFinding]] = {
            str(document.path): [] for document in documents
        }
        for item in findings:
            grouped[item.path].append(item)
        for path, rows in grouped.items():
            if path in keys:
                self.write(keys[path][0], rows)
        self.trim()

    def context(
        self,
        document: SourceDocument,
        config: ToolConfig,
        runtime: str,
        parents: dict[tuple[Path, str, bool], tuple[str, ...] | None] | None = None,
    ) -> str | None:
        try:
            return self._context(document, config, runtime, parents)
        except OSError:
            return None

    def _context(
        self,
        document: SourceDocument,
        config: ToolConfig,
        runtime: str,
        parents: dict[tuple[Path, str, bool], tuple[str, ...] | None] | None,
    ) -> str | None:
        if parents is None:
            parents = {}
        values: list[object] = [
            {
                key: value
                for key, value in asdict(config).items()
                if key != "timeout_seconds"
            },
            runtime,
        ]
        for parent in (document.path.parent, *document.path.parent.parents):
            key = (parent, config.name, config.use_project_config)
            if key not in parents:
                parents[key] = self._configuration(parent, config)
            files = parents[key]
            if files is None:
                return None
            values.extend(files)
        if config.name == "black" and config.use_project_config:
            for file in (
                document.working_directory
                / Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser()
                / "black",
                Path.home() / ".black",
            ):
                if file.is_file():
                    values.extend((str(file), file.read_text(encoding="utf-8")))
        return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()

    def _configuration(
        self, parent: Path, config: ToolConfig
    ) -> tuple[str, ...] | None:
        values: list[str] = []
        names = (
            {".git", ".hg", "pyproject.toml"}
            if config.name == "black"
            else self.CONFIGURATIONS
            | {
                prefix + suffix
                for prefix in (".prettierrc.", "prettier.config.")
                for suffix in ("js", "cjs", "mjs", "ts", "cts", "mts")
            }
        )
        for name in sorted(names):
            file = parent / name
            if file.is_symlink():
                return None
            if not file.exists():
                continue
            if config.name == "black" and name in {".git", ".hg"}:
                values.append(str(file))
            if config.name == "black":
                relevant = config.use_project_config and name == "pyproject.toml"
            else:
                if name.startswith(
                    (".prettierrc.", "prettier.config.")
                ) and name.endswith((".js", ".cjs", ".mjs", ".ts", ".cts", ".mts")):
                    return None
                relevant = name in self.CONFIGURATIONS - {"pyproject.toml"}
            if relevant and file.is_file():
                content = file.read_text(encoding="utf-8")
                if config.name == "prettier" and not self._prettier_config(
                    name, content
                ):
                    return None
                values.extend((str(file), content))
        return tuple(values)

    def _prettier_config(self, name: str, content: str) -> bool:
        if "plugins" in content:
            return False
        if name in {".editorconfig", ".prettierignore", ".gitignore"}:
            return True
        if name not in {"package.json", ".prettierrc", ".prettierrc.json"}:
            return False
        try:
            value = json.loads(content)
        except ValueError:
            return False
        if not isinstance(value, dict):
            return False
        return name != "package.json" or not isinstance(value.get("prettier"), str)

    def key(self, document: SourceDocument, context: str) -> str:
        value = "\0".join(
            (
                self.VERSION,
                sys.version,
                str(document.path),
                str(document.working_directory),
                document.source,
                context,
            )
        )
        return hashlib.sha256(value.encode()).hexdigest()
