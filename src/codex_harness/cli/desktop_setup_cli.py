import argparse
import json

from codex_harness.desktop.desktop_setup import DesktopSetup


def run(arguments: argparse.Namespace) -> int:
    setup = DesktopSetup(arguments.port)
    print(
        json.dumps(setup.plan(frontend=arguments.frontend_tools), indent=2), flush=True
    )
    if arguments.dry_run:
        return 0
    if not arguments.yes:
        raise ValueError(
            "Desktop setup requires approval of the displayed plan with --yes"
        )
    setup.apply(frontend=arguments.frontend_tools)
    return 0
