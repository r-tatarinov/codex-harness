from collections.abc import Callable
from dataclasses import replace

from codex_harness.checks.projects.project_settings import (
    LANGUAGES,
    PYTHON_ANALYZERS,
    ProjectSettings,
)
from codex_harness.installation.installation_options import InstallationOptions
from codex_harness.installation.installation_plan import InstallationPlan
from codex_harness.installation.project_setup import ProjectSetup

menu_error: ImportError | None = None
try:
    import questionary
    from rich.console import Console
except ImportError as exc:
    menu_error = exc


class SetupMenu:
    def __init__(
        self,
        setup: ProjectSetup,
        settings: ProjectSettings,
        options: InstallationOptions,
        *,
        automatic_analyzers: bool,
        confirmed: bool,
    ) -> None:
        self._setup = setup
        self._settings = settings
        self._saved = settings
        self._last_applied: ProjectSettings | None = None
        self._automatic_analyzers = automatic_analyzers
        self._options = options
        self._confirmed = confirmed
        if menu_error is not None:
            raise RuntimeError(
                'Install the terminal menu with python -m pip install "codex-harness[init]"'
            ) from menu_error
        self._console = Console()

    def select(self) -> InstallationPlan | None:
        plan = None
        while plan is None:
            action = self._action()
            if callable(action):
                plan = action()
            elif self._can_exit():
                return None
        return plan

    def applied(self) -> None:
        self._saved = self._settings
        self._last_applied = self._settings
        self._console.print("Changes applied and policy approved.")

    def failed(self, reason: str) -> None:
        self._last_applied = None
        self._console.print(reason, markup=False)
        self._console.print(
            "Initialization did not complete. Files or dependencies may already have changed; policy approval was not completed. Correct the problem and apply again, or run doctor."
        )

    def _action(self) -> Callable[[], InstallationPlan | None] | str | None:
        shared = self._options.global_scope
        if shared:
            self._console.print(
                "Global settings · stack detected in each trusted Codex project"
            )
        else:
            self._console.print(f"Project: {self._settings.root}", markup=False)
        choice = questionary.Choice
        languages = ", ".join(self._settings.languages) or "none"
        analyzers = ", ".join(self._settings.analyzers) or "none"
        choices = [
            choice(f"Languages and frameworks: {languages}", self._languages),
            choice(f"Analyzers: {analyzers}", self._analyzers),
            choice(f"Quality profile: {self._settings.profile}", self._profile),
        ]
        return questionary.select(
            "Global setup" if shared else "Project setup",
            choices=[
                *choices,
                choice("Preview and apply changes", self._preview),
                "Exit",
            ],
            use_jk_keys=False,
        ).ask()

    def _can_exit(self) -> bool:
        if self._settings == self._saved:
            return True
        return questionary.confirm(
            "Discard unapplied changes and exit?", default=False
        ).ask()

    def _languages(self) -> None:
        values = self._checkbox(
            "Languages and frameworks",
            {name: name for name in LANGUAGES},
            self._settings.languages,
        )
        if values is None or values == self._settings.languages:
            return
        analyzers = (
            self._setup.recommended(values)
            if self._automatic_analyzers
            else self._settings.analyzers
        )
        if self._update(replace(self._settings, languages=values, analyzers=analyzers)):
            self._options = replace(self._options, language_overrides=None)

    def _analyzers(self) -> None:
        action = questionary.select(
            "Analyzers",
            choices=[
                "Choose analyzers",
                "Select defaults for chosen languages",
                "Back",
            ],
            use_jk_keys=False,
        ).ask()
        if action == "Select defaults for chosen languages":
            defaults = self._setup.recommended(
                self._settings.languages, global_scope=self._options.global_scope
            )
            self._update(replace(self._settings, analyzers=defaults))
            self._automatic_analyzers = True
        elif action == "Choose analyzers":
            self._choose_analyzers()

    def _choose_analyzers(self) -> None:
        choices = {name: f"{name} (Python)" for name in PYTHON_ANALYZERS}
        choices.update(
            {
                "eslint": "eslint (JavaScript / TypeScript / Vue)",
                "prettier": "prettier (frontend formatting)",
                "tsc": "tsc (TypeScript types)",
                "vue-tsc": "vue-tsc (Vue / Nuxt types)",
            }
        )
        selected = self._settings.analyzers
        while True:
            values = self._checkbox("Analyzers", choices, selected)
            if values is None:
                return
            if self._update(replace(self._settings, analyzers=values)):
                self._automatic_analyzers = False
                return
            selected = values

    def _profile(self) -> None:
        value = questionary.select(
            "Quality profile (Enter: save and return; Ctrl+C: back)",
            choices=["strict", "recommended", "custom"],
            default=self._settings.profile,
            use_jk_keys=False,
        ).ask()
        if value is not None:
            self._update(replace(self._settings, profile=value))

    def _checkbox(
        self, title: str, choices: dict[str, str], selected: tuple[str, ...]
    ) -> tuple[str, ...] | None:
        values = questionary.checkbox(
            title,
            choices=[
                questionary.Choice(label, name, checked=name in selected)
                for name, label in choices.items()
            ],
            use_jk_keys=False,
            instruction="(Up/Down: move; Space: toggle; Enter: save selection and return to menu; Ctrl+C: return without saving this section)",
        ).ask()
        return None if values is None else tuple(values)

    def _update(self, candidate: ProjectSettings) -> bool:
        try:
            candidate.validate(global_scope=self._options.global_scope)
        except (ValueError, TypeError) as exc:
            self._console.print(str(exc), markup=False)
            return False
        self._settings = candidate
        return True

    def _preview(self) -> InstallationPlan | None:
        if self._settings == self._last_applied:
            self._console.print(
                "These settings were already applied; nothing to repeat."
            )
            return None
        try:
            plan = self._setup.plan(self._settings, self._options)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            self._console.print(str(exc), markup=False)
            return None
        if plan.shared_tools and plan.packages and (not plan.options.install_deps):
            self._console.print_json(data=plan.shared_tools)
            if not questionary.confirm(
                "Install the listed shared tools with npm in the Harness directory?",
                default=False,
            ).ask():
                return None
            plan = replace(plan, options=replace(self._options, install_deps=True))
        self._console.print_json(data=plan.summary)
        return plan if self._confirm_apply() else None

    def _confirm_apply(self) -> bool:
        if self._confirmed:
            return True
        action = questionary.select(
            "Apply these changes and approve this policy?",
            choices=["Return to menu", "Apply"],
            use_jk_keys=False,
        ).ask()
        return action == "Apply"
