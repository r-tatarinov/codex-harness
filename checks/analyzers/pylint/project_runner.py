import io
import json
import sys
from glob import escape

from pylint.lint import Run
from pylint.reporters import CollectingReporter
from pylint.reporters.json_reporter import JSON2Reporter


def main() -> None:
    options, documents = json.load(sys.stdin)
    reporter = CollectingReporter()
    runner = None
    for path, source in documents:
        sys.stdin = io.TextIOWrapper(io.BytesIO(source.encode("utf-8")))
        if runner is None:
            arguments = [*options, "--jobs=1", "--from-stdin", "--", escape(path)]
            runner = Run(arguments, reporter=reporter, exit=False)
        else:
            runner.linter.check([path])
    json.dump(
        {
            "messages": [
                JSON2Reporter.serialize(message) for message in reporter.messages
            ]
        },
        sys.stdout,
    )


if __name__ == "__main__":
    main()
