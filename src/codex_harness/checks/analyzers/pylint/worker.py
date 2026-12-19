from typing import cast

from pylint.lint import PyLinter, parallel
from pylint.reporters import CollectingReporter
from pylint.reporters.json_reporter import JSONMessage

from .pylint_batch import PylintBatch


def initialize(linter: PyLinter) -> None:
    parallel._worker_linter = linter
    linter.set_reporter(CollectingReporter())
    linter.open()


def check_group(documents: list[tuple[str, str]]) -> list[JSONMessage]:
    linter = cast(PyLinter, parallel._worker_linter)
    reporter = cast(CollectingReporter, linter.reporter)
    batch = PylintBatch(linter, reporter)
    return batch.analyze(documents)
