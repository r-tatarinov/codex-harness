import hashlib
import io
import multiprocessing
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from glob import escape

import dill
from pylint.lint import Run, parallel
from pylint.reporters import CollectingReporter
from pylint.reporters.json_reporter import JSON2Reporter, JSONMessage

from .batch import PylintBatch
from .worker import check_group


class PylintProject:
    RUN = Run
    REPORTER = CollectingReporter
    SERIALIZER = JSON2Reporter
    BATCH = PylintBatch

    def analyze(
        self,
        options: list[str],
        documents: list[tuple[str, str]],
        workers: int = 1,
    ) -> list[JSONMessage]:
        if not documents:
            return []
        if os.name != "nt" and workers > 1:
            initializer = next(
                (
                    index
                    for index, (path, _) in enumerate(documents)
                    if os.path.basename(path) == "__init__.py"
                ),
                0,
            )
            if initializer:
                documents = [
                    documents[initializer],
                    *documents[:initializer],
                    *documents[initializer + 1 :],
                ]
        reporter = self.REPORTER()
        path, source = documents[0]
        sys.stdin = io.TextIOWrapper(io.BytesIO(source.encode("utf-8")))
        runner = self.RUN(
            [*options, "--jobs=1", "--from-stdin", "--", escape(path)],
            reporter=reporter,
            exit=False,
        )
        messages = [self.SERIALIZER.serialize(message) for message in reporter.messages]
        if os.name == "nt" or workers < 2 or len(documents) <= workers:
            batch = self.BATCH(runner.linter, reporter)
            return messages + batch.analyze(documents[1:])
        payload = dill.dumps(runner.linter)
        groups: list[list[tuple[str, str]]] = [[] for _ in range(workers)]
        for path, source in documents[1:]:
            identity = hashlib.sha256(os.fsencode(os.path.relpath(path))).digest()
            worker = int.from_bytes(identity[:8], "big") % workers
            groups[worker].append((path, source))
        with ProcessPoolExecutor(
            max_workers=workers,
            mp_context=multiprocessing.get_context("fork"),
            initializer=parallel._worker_initialize,
            initargs=(payload,),
        ) as pool:
            for output in pool.map(check_group, groups):
                messages.extend(output)
        return messages
