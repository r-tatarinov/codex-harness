import argparse
import importlib
import json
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
        values.update(interactive_settings(settings))
        settings = setup.settings(values)
    changes = setup.preview(settings)
    print(
        json.dumps(
            {"changes": changes, "install_dependencies": arguments.install_deps},
            indent=2,
        )
    )
    if arguments.dry_run:
        return 0
    confirmed = arguments.yes
    if not arguments.non_interactive and not confirmed:
        confirmed = (
            importlib.import_module("questionary")
            .confirm("Apply these changes and approve this policy?", default=False)
            .ask()
        )
    if not confirmed:
        raise ValueError("No changes applied; use --yes after reviewing --dry-run")
    if arguments.install_deps:
        install_dependencies(settings, arguments.package_manager)
    setup.apply(changes)
    quality = ConfigurationLoader(CONFIG_PATH).load_for(
        root, HARNESS_ROOT, approved=False
    )
    verify_dependencies(quality, root, NodeProcess())
    identity = policy.identity(policy.load())
    policy.approve(identity)
    print(f"Policy approved: {identity}. Review the registered hooks in Codex /hooks.")
    return 0


def run_policy(arguments: argparse.Namespace) -> int:
    policy = ProjectPolicy(arguments.cwd, HARNESS_ROOT)
    settings = policy.load()
    identity = policy.identity(settings)
    print(json.dumps({"root": settings.root, "identity": identity}, indent=2))
    if arguments.approve:
        policy.approve(arguments.approve)
    return 0


def interactive_settings(settings: ProjectSettings) -> dict:
    questionary = importlib.import_module("questionary")
    values = {}
    choices = {
        "languages": ["python", "javascript", "typescript", "vue", "nuxt"],
        "analyzers": [
            "ruff",
            "flake8",
            "pylint",
            "black",
            "mypy",
            "eslint",
            "prettier",
            "tsc",
            "vue-tsc",
        ],
    }
    for key, names in choices.items():
        selected = questionary.checkbox(
            key.title(),
            choices=[
                questionary.Choice(name, checked=name in getattr(settings, key))
                for name in names
            ],
        ).ask()
        if selected is None:
            raise ValueError("Initialization cancelled")
        values[key] = ",".join(selected)
    profile = questionary.select(
        "Quality profile",
        choices=["strict", "recommended", "custom"],
        default=settings.profile,
    ).ask()
    if profile is None:
        raise ValueError("Initialization cancelled")
    values["profile"] = profile
    console = importlib.import_module("rich.console").Console()
    console.print(
        "The next step previews configuration and hook changes before approval."
    )
    return values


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
