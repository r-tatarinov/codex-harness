import argparse
import subprocess
import sys
from pathlib import Path

from installer_builder import InstallerBuilder


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a desktop installer from a release wheel"
    )
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--pip-wheel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--platform", choices=("payload", "linux", "windows", "macos"), required=True
    )
    arguments = parser.parse_args()
    try:
        result = InstallerBuilder(
            arguments.wheel, arguments.output, arguments.pip_wheel
        ).build(arguments.platform)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"Installer build failed: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


raise SystemExit(main())
