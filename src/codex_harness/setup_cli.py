import argparse
import json
import subprocess
from pathlib import Path

from .checks.analyzers.frontend.installation import (
    install_dependencies,
    prepare_nuxt,
    probe,
)
from .checks.analyzers.frontend.process import NodeProcess
from .checks.analyzers.registry import BUILTIN_ANALYZERS
from .checks.config import CONFIG_PATH, HARNESS_ROOT
from .checks.config.loader import ConfigurationLoader
from .checks.config.schema import QualityConfig
from .checks.projects.detection import StackDetector
from .checks.projects.policy import ProjectPolicy
from .checks.projects.schema import ProjectSettings
from .doctor.installation import InstallationInspector
from .hook_registration import HookRegistration
from .project_setup import ProjectSetup
from .setup_menu import SetupMenu


def configure_init(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--profile", choices=["recommended", "strict", "custom"])
    parser.add_argument("--languages")
    parser.add_argument("--analyzers")
    parser.add_argument(
        "--prepare-nuxt", action=argparse.BooleanOptionalAction, default=None
    )
    parser.add_argument("--package-manager", choices=["npm", "pnpm", "yarn"])
    parser.add_argument("--install-deps", action="store_true")
    parser.add_argument("--non-interactive", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--yes", action="store_true")


def run_init(arguments: argparse.Namespace) -> int:
    root = arguments.cwd.resolve()
    policy = ProjectPolicy(root, HARNESS_ROOT)
    registration = HookRegistration(root, InstallationInspector().scripts())
    setup = ProjectSetup(policy, registration, StackDetector())
    values = vars(arguments).copy()
    settings = setup.settings(values)
    if not arguments.non_interactive and not arguments.dry_run:
        menu = SetupMenu(
            setup,
            settings,
            automatic_analyzers=arguments.analyzers is None
            and not (root / ".codex/harness.toml").exists(),
            install_dependencies=arguments.install_deps,
            confirmed=arguments.yes,
        )
        return run_interactive_init(arguments, setup, policy, menu)
    changes = setup.preview(settings)
    print(
        json.dumps(
            {"changes": changes, "install_dependencies": arguments.install_deps},
            indent=2,
        )
    )
    if arguments.dry_run:
        return 0
    if not arguments.yes:
        raise ValueError("No changes applied; use --yes after reviewing --dry-run")
    run_setup(arguments, setup, policy, settings, changes)
    return 0


def run_interactive_init(
    arguments: argparse.Namespace,
    setup: ProjectSetup,
    policy: ProjectPolicy,
    menu: SetupMenu,
) -> int:
    result = 0
    while (selection := menu.select()) is not None:
        settings, changes = selection
        try:
            run_setup(arguments, setup, policy, settings, changes)
        except (
            ImportError,
            OSError,
            ValueError,
            TypeError,
            KeyError,
            RuntimeError,
            subprocess.SubprocessError,
        ) as exc:
            result = 1
            menu.failed(str(exc))
        else:
            result = 0
            menu.applied()
    return result


def run_setup(
    arguments: argparse.Namespace,
    setup: ProjectSetup,
    policy: ProjectPolicy,
    settings: ProjectSettings,
    changes: dict[str, str],
) -> None:
    if arguments.install_deps:
        install_dependencies(settings, arguments.package_manager)
    setup.apply(changes)
    quality = ConfigurationLoader(CONFIG_PATH).load_for(
        settings.path, HARNESS_ROOT, approved=False
    )
    verify_dependencies(quality, settings.path, NodeProcess())
    identity = policy.identity(policy.load())
    policy.approve(identity)
    print(f"Policy approved: {identity}. Review the registered hooks in Codex /hooks.")


def run_policy(arguments: argparse.Namespace) -> int:
    policy = ProjectPolicy(arguments.cwd, HARNESS_ROOT)
    settings = policy.load()
    identity = policy.identity(settings)
    print(json.dumps({"root": settings.root, "identity": identity}, indent=2))
    if arguments.approve:
        policy.approve(arguments.approve)
    return 0


def verify_dependencies(
    settings: QualityConfig, root: Path, process: NodeProcess
) -> None:
    for cls in BUILTIN_ANALYZERS:
        tool = settings.tools.get(cls.name)
        if tool is not None and tool.enabled and not cls().available(root):
            raise RuntimeError(f"Missing local dependency for {cls.name}; run doctor")
    prepare_nuxt(process, settings)
    for name in ("eslint", "prettier", "tsc", "vue-tsc"):
        tool = settings.tools.get(name)
        if tool is not None and tool.enabled:
            probe(process, tool)
