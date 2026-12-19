from codex_harness.errors import OPERATION_ERRORS

from .harness_arguments import HarnessArguments
from .harness_command import HarnessCommand


def main() -> int:
    command = HarnessCommand(HarnessArguments().parse())
    try:
        return command.run()
    except OPERATION_ERRORS as exc:
        command.report_failure(exc)
        return 1
