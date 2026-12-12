import importlib
from collections.abc import Callable
from dataclasses import replace

from .checks.projects.parsing import validate_project
from .checks.projects.schema import PYTHON_ANALYZERS, ProjectSettings
from .installation_schema import InstallationOptions, InstallationPlan
from .project_setup import ProjectSetup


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
        self._questionary = importlib.import_module("questionary")
        self._console = importlib.import_module("rich.console").Console()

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
        self._options = replace(self._options, instructions="keep")
        self._console.print("Changes applied and policy approved.")

    def failed(self, reason: str) -> None:
        self._last_applied = None
        self._console.print(reason, markup=False)
        self._console.print(
            "Initialization did not complete. Files or dependencies may already "
            "have changed; policy approval was not completed. "
            "Correct the problem and apply again, or run doctor."
        )

    def _action(self) -> Callable[[], InstallationPlan | None] | str | None:
        shared = self._options.global_scope
        if shared:
            self._console.print(
                "Global settings · stack detected in each trusted Codex project"
            )
        else:
            self._console.print(f"Project: {self._settings.root}", markup=False)
        choice = self._questionary.Choice
        languages = ", ".join(self._settings.languages) or "none"
        analyzers = ", ".join(self._settings.analyzers) or "none"
        choices = [
            choice(f"Analyzers: {analyzers}", self._analyzers),
            choice(f"Quality profile: {self._settings.profile}", self._profile),
        ]
        if not shared:
            choices.insert(
                0, choice(f"Languages and frameworks: {languages}", self._languages)
            )
            choices.append(
                choice(
                    f"Project instructions (AGENTS.md): {self._options.instructions}",
                    self._choose_instructions,
                )
            )
        return self._questionary.select(
            "Global setup" if shared else "Project setup",
            choices=[
                *choices,
                choice("Preview and apply changes", self._preview),
                "Exit",
            ],
            use_jk_keys=False,
        ).ask()

    def _can_exit(self) -> bool:
        if self._settings == self._saved and self._options.instructions == "keep":
            return True
        return self._questionary.confirm(
            "Discard unapplied changes and exit?", default=False
        ).ask()

    def _languages(self) -> None:
        values = self._checkbox(
            "Languages and frameworks",
            {
                name: name
                for name in ("python", "javascript", "typescript", "vue", "nuxt")
            },
            self._settings.languages,
        )
        if values is None:
            return
        analyzers = (
            self._setup.recommended(values)
            if self._automatic_analyzers
            else self._settings.analyzers
        )
        self._update(replace(self._settings, languages=values, analyzers=analyzers))

    def _analyzers(self) -> None:
        action = self._questionary.select(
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
        value = self._questionary.select(
            "Quality profile (Enter: save and return; Ctrl+C: back)",
            choices=["strict", "recommended", "custom"],
            default=self._settings.profile,
            use_jk_keys=False,
        ).ask()
        if value is not None:
            self._update(replace(self._settings, profile=value))

    def _choose_instructions(self) -> None:
        choice = self._questionary.Choice
        action = self._questionary.select(
            "Project AGENTS.md (your own instructions take priority)",
            choices=[
                choice("Keep unchanged", "keep"),
                choice("Install or update Harness recommendations", "install"),
                choice("Remove only the Harness block", "remove"),
            ],
            default=self._options.instructions,
            use_jk_keys=False,
        ).ask()
        if action is not None:
            self._options = replace(self._options, instructions=action)

    def _checkbox(
        self, title: str, choices: dict[str, str], selected: tuple[str, ...]
    ) -> tuple[str, ...] | None:
        values = self._questionary.checkbox(
            title,
            choices=[
                self._questionary.Choice(label, name, checked=name in selected)
                for name, label in choices.items()
            ],
            use_jk_keys=False,
            instruction="(Up/Down: move; Space: toggle; Enter: save selection and "
            "return to menu; Ctrl+C: return without saving this section)",
        ).ask()
        return None if values is None else tuple(values)

    def _update(self, candidate: ProjectSettings) -> bool:
        try:
            validate_project(candidate, global_scope=self._options.global_scope)
        except (ValueError, TypeError) as exc:
            self._console.print(str(exc), markup=False)
            return False
        self._settings = candidate
        return True

    def _preview(self) -> InstallationPlan | None:
        if (
            self._settings == self._last_applied
            and self._options.instructions == "keep"
        ):
            self._console.print(
                "These settings were already applied; nothing to repeat."
            )
            return None
        try:
            plan = self._setup.plan(self._settings, self._options)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            self._console.print(str(exc), markup=False)
            return None
        self._console.print_json(data=plan.summary)
        return plan if self._confirm_apply() else None

    def _confirm_apply(self) -> bool:
        if self._confirmed:
            return True
        action = self._questionary.select(
            "Apply these changes and approve this policy?",
            choices=["Return to menu", "Apply"],
            use_jk_keys=False,
        ).ask()
        return action == "Apply"
