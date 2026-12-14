import argparse
import json
import sys

from .checks.config import HARNESS_ROOT
from .checks.projects.detection import StackDetector
from .checks.projects.files import ProjectLocator
from .checks.projects.policy import ProjectPolicy
from .doctor.installation import InstallationInspector
from .errors import OPERATION_ERRORS
from .hook_registration import HookRegistration
from .installation_schema import InstallationOptions, InstallationPlan
from .project_setup import ProjectSetup
from .setup_menu import SetupMenu


def run_init(arguments: argparse.Namespace) -> int:
    root = arguments.cwd.resolve()
    policy = ProjectPolicy(root, HARNESS_ROOT)
    registration = HookRegistration(root, InstallationInspector().scripts())
    setup = ProjectSetup(policy, registration, StackDetector())
    select = setup.global_settings if arguments.global_scope else setup.settings
    settings = select(project_overrides(arguments))
    options = InstallationOptions(
        install_deps=arguments.install_deps,
        package_manager=arguments.package_manager,
        global_scope=arguments.global_scope,
    )
    if arguments.non_interactive or arguments.dry_run:
        return run_non_interactive_init(setup, setup.plan(settings, options), arguments)
    menu = SetupMenu(
        setup,
        settings,
        options,
        automatic_analyzers=arguments.analyzers is None
        and not arguments.global_scope
        and "analyzers" not in policy.local_values(),
        confirmed=arguments.yes,
    )
    return run_interactive_init(setup, menu)


def project_overrides(arguments: argparse.Namespace) -> dict:
    overrides = {}
    for key in ("languages", "analyzers", "profile", "prepare_nuxt"):
        value = getattr(arguments, key)
        if value is not None:
            overrides[key] = (
                value.split(",") if key in {"languages", "analyzers"} else value
            )
    return overrides


def run_non_interactive_init(
    setup: ProjectSetup, plan: InstallationPlan, arguments: argparse.Namespace
) -> int:
    print(json.dumps(plan.summary, indent=2))
    if arguments.dry_run:
        return 0
    if not arguments.yes:
        raise ValueError("No changes applied; use --yes after reviewing --dry-run")
    run_setup(setup, plan)
    return 0


def run_interactive_init(setup: ProjectSetup, menu: SetupMenu) -> int:
    result = 0
    while (plan := menu.select()) is not None:
        try:
            run_setup(setup, plan)
        except OPERATION_ERRORS as exc:
            result = 1
            menu.failed(str(exc))
        else:
            result = 0
            menu.applied()
    return result


def run_setup(setup: ProjectSetup, plan: InstallationPlan) -> None:
    identity = setup.apply_plan(plan, approve_installed=True)
    print(f"Policy approved: {identity}. Review the registered hooks in Codex /hooks.")


def run_repair(arguments: argparse.Namespace) -> int:
    root = ProjectLocator(HARNESS_ROOT).find(arguments.cwd)
    if root is None:
        raise ValueError("No Harness project found; initialize the project first")
    policy = ProjectPolicy(root, HARNESS_ROOT)
    if not policy.defaults.project_directory(root):
        raise ValueError(
            "Select a project with --cwd; use init --global for shared settings"
        )
    registration = HookRegistration(root, InstallationInspector().scripts())
    setup = ProjectSetup(policy, registration, StackDetector())
    options = InstallationOptions(package_manager=arguments.package_manager)
    settings = setup.settings()
    plan = setup.plan(settings, options)
    shared = None
    if (
        plan.packages
        and arguments.package_manager is None
        and "nuxt" not in plan.packages
    ):
        shared = setup.shared
    elif plan.packages:
        options = InstallationOptions(
            install_deps=True, package_manager=arguments.package_manager
        )
        plan = setup.plan(settings, options)
    print(
        json.dumps(
            plan.summary
            | {
                "changes": plan.diffs,
                "install_shared_tools": shared is not None,
                "shared_tools": shared.plan() if shared else None,
            },
            indent=2,
        )
    )
    if arguments.dry_run:
        return 0
    if not arguments.yes and not confirm_repair():
        return 0
    if shared is not None:
        shared.install()
        updated = setup.plan(settings, options)
        if (updated.previous, updated.changes, updated.digest) != (
            plan.previous,
            plan.changes,
            plan.digest,
        ):
            raise ValueError(
                "Project configuration changed during repair; review it again"
            )
        plan = updated
    run_setup(setup, plan)
    return 0


def confirm_repair() -> bool:
    if not sys.stdin.isatty():
        raise ValueError(
            "No changes applied; use --yes to approve the displayed repair plan"
        )
    try:
        answer = input("Apply this repair plan and approve its policy? [y/N] ")
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer.strip().lower() in {"y", "yes"}:
        return True
    print("No changes applied")
    return False


def run_policy(arguments: argparse.Namespace) -> int:
    policy = ProjectPolicy(arguments.cwd, HARNESS_ROOT)
    settings = policy.load()
    identity = policy.identity(settings)
    print(json.dumps({"root": settings.root, "identity": identity}, indent=2))
    if arguments.approve:
        policy.approve(arguments.approve)
    return 0
