import ast
import json
import sys

from flake8_functions.checker import FunctionChecker


def main() -> int:
    request = json.load(sys.stdin)
    findings = False
    for document in request["documents"]:
        checker = FunctionChecker(
            ast.parse(document["source"], filename=document["path"]), document["path"]
        )
        checker.max_function_length = request["limit"]
        for row, column, message, _ in checker.run():
            code, text = message.split(" ", 1)
            if code == "CFQ001":
                findings = True
                print(
                    f"{document['path']}\x1f{row}\x1f{column + 1}\x1f{code}\x1f{text}"
                )
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
