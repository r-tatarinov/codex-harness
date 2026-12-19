import argparse
from difflib import unified_diff

from codex_harness.checks.file_formatting import FileFormatting


class FormattingCommand:
    FORMATTER = FileFormatting

    def __init__(self, arguments: argparse.Namespace) -> None:
        self.arguments = arguments
        self.formatter = self.FORMATTER(arguments.cwd)

    def run(self) -> int:
        plan = self.formatter.preview(self.arguments.paths)
        if self.arguments.write:
            self.formatter.apply(
                plan,
                lambda path: print(f"Formatted: {path.relative_to(plan.root)}"),
            )
        for path in plan.skipped:
            print(f"Skipped ignored file: {path.relative_to(plan.root)}")
        for edit in plan.edits:
            name = edit.path.relative_to(plan.root)
            if not edit.changed:
                print(f"Unchanged: {name}")
            elif not self.arguments.write:
                print(
                    "".join(
                        unified_diff(
                            edit.original.decode("utf-8").splitlines(keepends=True),
                            edit.formatted.decode("utf-8").splitlines(keepends=True),
                            fromfile=str(name),
                            tofile=str(name),
                        )
                    ),
                    end="",
                )
        return 0
