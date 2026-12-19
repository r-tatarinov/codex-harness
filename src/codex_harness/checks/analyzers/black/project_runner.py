import json
import os
import sys

from .black_formatter import BlackFormatter


def main() -> None:
    options, paths, workers = json.load(sys.stdin)
    os.environ.pop("GITHUB_OUTPUT", None)
    project = BlackFormatter(workers)
    json.dump(project.run(options, paths), sys.stdout)


if __name__ == "__main__":
    main()
