import gc
import json
import sys

from .pylint_project import PylintProject


def main() -> None:
    gc.disable()
    options, documents, workers = json.load(sys.stdin)
    project = PylintProject()
    sys.stdout.write(
        json.dumps({"messages": project.analyze(options, documents, workers)})
    )


if __name__ == "__main__":
    main()
