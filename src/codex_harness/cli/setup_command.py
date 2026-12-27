import argparse
import json
import sys
from dataclasses import replace

from codex_harness.checks.config import HARNESS_ROOT
from codex_harness.checks.projects.project_locator import ProjectLocator
from codex_harness.checks.projects.project_policy import ProjectPolicy
from codex_harness.doctor.installation_inspector import InstallationInspector
from codex_harness.errors import OPERATION_ERRORS
from codex_harness.installation.hook_registration import HookRegistration
from codex_harness.installation.installation_options import InstallationOptions
from codex_harness.installation.installation_plan import InstallationPlan
from codex_harness.installation.project_setup import ProjectSetup

from .setup_menu import SetupMenu


class SetupCommand:
    HOOK_REGISTRATION = HookRegistration
    INSTALLATION_INSPECTOR = InstallationInspector
    PROJECT_LOCATOR = ProjectLocator
    PROJECT_POLICY = ProjectPolicy
    PROJECT_SETUP = ProjectSetup
    SETUP_MENU = SetupMenu

    def __init__(self, arguments: argparse.Namespace) -> None:
        self.arguments = arguments
        self._installation = self.INSTALLATION_INSPECTOR()
        self._locator = self.PROJECT_LOCATOR(HARNESS_ROOT)

    def run_init(self) -> int:
        root = self.arguments.cwd.resolve()
        policy = self.PROJECT_POLICY(root, HARNESS_ROOT)
        registration = self.HOOK_REGISTRATION(root, self._installation.scripts())
        setup = self.PROJECT_SETUP(policy, registration)
        select = (
            setup.global_settings if self.arguments.global_scope else setup.settings
        )
        settings = select(self.project_overrides())
        local = {} if self.arguments.global_scope else policy.local_values()
        options = InstallationOptions(
            install_deps=self.arguments.install_deps,
            package_manager=self.arguments.package_manager,
            global_scope=self.arguments.global_scope,
            language_overrides=(
                local.get("language_overrides")
                if self.arguments.languages is None
                else None
            ),
        )
        _, codex = self._installation.codex()
        if self.arguments.non_interactive or self.arguments.dry_run:
            return self.run_non_interactive_init(
                setup, setup.plan(settings, options), codex.detail
            )
        print(codex.detail)
        menu = self.SETUP_MENU(
            setup,
            settings,
            options,
            automatic_analyzers=self.arguments.analyzers is None
            and (not self.arguments.global_scope)
            and ("analyzers" not in local),
            confirmed=self.arguments.yes,
        )
        return self.run_interactive_init(setup, menu)

    def project_overrides(self) -> dict:
        overrides = {}
        for key in ("languages", "analyzers", "profile", "prepare_nuxt"):
            value = getattr(self.arguments, key)
            if value is not None:
                overrides[key] = (
                    value.split(",") if key in {"languages", "analyzers"} else value
                )
        return overrides

    def run_non_interactive_init(
        self, setup: ProjectSetup, plan: InstallationPlan, codex: str
    ) -> int:
        print(json.dumps(plan.summary | {"codex": codex}, indent=2))
        if self.arguments.dry_run:
            return 0
        if not self.arguments.yes:
            raise ValueError("No changes applied; use --yes after reviewing --dry-run")
        self.run_setup(setup, plan)
        return 0

    def run_interactive_init(self, setup: ProjectSetup, menu: SetupMenu) -> int:
        result = 0
        while (plan := menu.select()) is not None:
            try:
                self.run_setup(setup, plan)
            except OPERATION_ERRORS as exc:
                result = 1
                menu.failed(str(exc))
            else:
                result = 0
                menu.applied()
        return result

    def run_repair(self) -> int:
        root = self._locator.find(self.arguments.cwd)
        if root is None:
            raise ValueError("No Harness project found; initialize the project first")
        policy = self.PROJECT_POLICY(root, HARNESS_ROOT)
        if not policy.defaults.project_directory(root):
            raise ValueError(
                "Select a project with --cwd; use init --global for shared settings"
            )
        registration = self.HOOK_REGISTRATION(root, self._installation.scripts())
        setup = self.PROJECT_SETUP(policy, registration)
        options = InstallationOptions(
            package_manager=self.arguments.package_manager,
            language_overrides=policy.local_values().get("language_overrides"),
        )
        settings = setup.settings()
        plan = setup.plan(settings, options)
        shared = None
        if (
            plan.packages
            and self.arguments.package_manager is None
            and ("nuxt" not in plan.packages)
        ):
            shared = setup.shared
        elif plan.packages:
            options = replace(options, install_deps=True)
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
        if self.arguments.dry_run:
            return 0
        if not self.arguments.yes and (not self.confirm_repair()):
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
        self.run_setup(setup, plan)
        return 0

    def run_setup(self, setup: ProjectSetup, plan: InstallationPlan) -> None:
        identity = setup.apply_plan(plan, approve_installed=True)
        print(
            f"Policy approved: {identity}. Review the registered hooks in Codex /hooks."
        )

    def confirm_repair(self) -> bool:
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

    def run_policy(self) -> int:
        policy = self.PROJECT_POLICY(self.arguments.cwd, HARNESS_ROOT)
        settings = policy.load()
        identity = policy.identity(settings)
        print(json.dumps({"root": settings.root, "identity": identity}, indent=2))
        if self.arguments.approve:
            policy.approve(self.arguments.approve)
        return 0
