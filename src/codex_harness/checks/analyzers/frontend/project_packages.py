import os
import subprocess
from pathlib import Path

from codex_harness.checks.analyzers.frontend.packages import LOCKFILES

from .frontend_environment import FrontendEnvironment


class ProjectPackages:
    FRONTEND_ENVIRONMENT = FrontendEnvironment

    def __init__(self, root: Path) -> None:
        self.root = root
        self.environment = self.FRONTEND_ENVIRONMENT(root)

    def install_dependencies(
        self, manager: str, packages: tuple[str, ...], *, quiet: bool
    ) -> None:
        node = self.environment.executable("node")
        if node is None:
            raise RuntimeError("Node is missing; Harness never installs Node")
        binary = self.environment.executable(manager)
        if binary is None:
            raise RuntimeError(
                f"Install {manager} yourself before installing dependencies"
            )
        arguments = self._install_arguments(manager, packages)
        output = subprocess.DEVNULL if quiet else None
        command = [binary]
        if os.name == "nt" and manager == "npm":
            script = Path(binary).parent / "node_modules/npm/bin/npm-cli.js"
            if not script.is_file():
                raise RuntimeError(
                    "Cannot find npm-cli.js beside the installed npm launcher"
                )
            command = [node, str(script)]
        subprocess.run(
            [*command, *arguments],
            cwd=self.root,
            stdin=output,
            stdout=output,
            stderr=output,
            check=True,
            timeout=300,
        )

    def package_manager(self, raw: dict) -> str | None:
        value = raw.get("packageManager", "")
        if not isinstance(value, str):
            raise TypeError("packageManager must be a string")
        declared = value.partition("@")[0]
        found = [
            name for name, file in LOCKFILES.items() if (self.root / file).exists()
        ]
        if len(found) > 1:
            return None
        if declared in LOCKFILES:
            return declared
        return found[0] if found else "npm"

    def _install_arguments(self, manager: str, packages: tuple[str, ...]) -> list[str]:
        additions = [pin for pin in packages if pin.rfind("@") > 0]
        if manager == "npm":
            args = ["--prefix", str(self.root), "--global=false", "install"]
            return (
                [*args, "--save-dev", "--save-exact", *additions] if additions else args
            )
        return ["add", "-D", "-E", *additions] if additions else ["install"]
