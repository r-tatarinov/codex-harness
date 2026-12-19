import json
import sys

from .black_formatter import BlackFormatter


def main() -> None:
    options, documents, workers = json.load(sys.stdin)
    formatter = BlackFormatter(workers)
    json.dump(formatter.format_sources(options, documents), sys.stdout)


if __name__ == "__main__":
    main()
