from .arguments import HarnessArguments
from .commands import HarnessCommand
from .errors import OPERATION_ERRORS


def main() -> int:
    command = HarnessCommand(HarnessArguments().parse())
    try:
        return command.run()
    except OPERATION_ERRORS as exc:
        command.report_failure(exc)
        return 1
