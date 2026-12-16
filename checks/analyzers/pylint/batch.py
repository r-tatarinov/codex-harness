import io
import sys

from pylint.lint import PyLinter
from pylint.lint.expand_modules import discover_package_path
from pylint.lint.utils import augmented_sys_path
from pylint.reporters import CollectingReporter
from pylint.reporters.json_reporter import JSON2Reporter, JSONMessage
from pylint.reporters.progress_reporters import ProgressReporter


class PylintBatch:
    SERIALIZER = JSON2Reporter
    PROGRESS = ProgressReporter

    def __init__(self, linter: PyLinter, reporter: CollectingReporter) -> None:
        self.linter = linter
        self.reporter = reporter

    def analyze(self, documents: list[tuple[str, str]]) -> list[JSONMessage]:
        self.reporter.reset()
        if not documents:
            return []
        if self.linter._dynamic_plugins:
            self._check_plugin_files(documents)
        else:
            self._check_builtin_files(documents)
        return [
            self.SERIALIZER.serialize(message) for message in self.reporter.messages
        ]

    def _check_plugin_files(self, documents: list[tuple[str, str]]) -> None:
        for path, source in documents:
            sys.stdin = io.TextIOWrapper(io.BytesIO(source.encode("utf-8")))
            self.linter.check([path])

    def _check_builtin_files(self, documents: list[tuple[str, str]]) -> None:
        self.linter.initialize()
        checkers = self.linter.prepare_checkers()
        progress = self.PROGRESS(self.linter.verbose)
        with self.linter._astroid_module_checker() as check:
            for index, (path, source) in enumerate(documents):
                if index:
                    for checker in reversed(checkers):
                        checker.close()
                    for checker in checkers:
                        checker.open()
                root = discover_package_path(path, self.linter.config.source_roots)
                with augmented_sys_path([root]):
                    trees = self.linter._get_asts(
                        self.linter._get_file_descr_from_stdin(path),
                        source.replace("\r\n", "\n").replace("\r", "\n"),
                        progress,
                    )
                    self.linter._lint_files(trees, check, progress)
