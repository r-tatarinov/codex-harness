import importlib
from dataclasses import replace

from .checks.projects.parsing import selected_analyzers, validate_project
from .checks.projects.schema import ProjectSettings
from .project_setup import ProjectSetup


class SetupMenu:
    def __init__(
        self,
        setup: ProjectSetup,
        settings: ProjectSettings,
        *,
        automatic_analyzers: bool,
        install_dependencies: bool,
        confirmed: bool,
    ) -> None:
        self._setup = setup
        self._settings = settings
        self._saved = settings
        self._last_applied: ProjectSettings | None = None
        self._automatic_analyzers = automatic_analyzers
        self._install_dependencies = install_dependencies
        self._confirmed = confirmed
        self._questionary = importlib.import_module("questionary")
        self._console = importlib.import_module("rich.console").Console()

    def select(self) -> tuple[ProjectSettings, dict[str, str]] | None:
        while True:
            action = self._action()
            if action in (None, "exit"):
                if (
                    self._settings == self._saved
                    or self._questionary.confirm(
                        "Discard unapplied changes and exit?", default=False
                    ).ask()
                ):
                    return None
            elif action == "languages":
                self._languages()
            elif action == "analyzers":
                self._analyzers()
            elif action == "profile":
                self._profile()
            elif action == "apply":
                changes = self._preview()
                if changes is not None:
                    return self._settings, changes

    def applied(self) -> None:
        self._saved = self._settings
        self._last_applied = self._settings
        self._console.print("Changes applied and policy approved.")

    def failed(self, reason: str) -> None:
        self._last_applied = None
        self._console.print(reason, markup=False)
        self._console.print(
            "Initialization did not complete. Files or dependencies may already "
            "have changed; policy approval was not completed. "
            "Correct the problem and apply again, or run doctor."
        )

    def _action(self) -> str | None:
        self._console.print(f"Project: {self._settings.root}", markup=False)
        choices = [
            (
                f"Languages and frameworks: {', '.join(self._settings.languages) or 'none'}",
                "languages",
            ),
            (
                f"Analyzers: {', '.join(self._settings.analyzers) or 'none'}",
                "analyzers",
            ),
            (f"Quality profile: {self._settings.profile}", "profile"),
            ("Preview and apply changes", "apply"),
            ("Exit", "exit"),
        ]
        return self._questionary.select(
            "Project setup",
            choices=[
                self._questionary.Choice(label, value) for label, value in choices
            ],
            use_jk_keys=False,
        ).ask()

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
            validate_project(candidate)
        except (ValueError, TypeError) as exc:
            self._console.print(str(exc), markup=False)
            return False
        self._settings = candidate
        return True

    def _languages(self) -> None:
        values = self._checkbox(
            "Languages and frameworks",
            {
                name: name
                for name in ("python", "javascript", "typescript", "vue", "nuxt")
            },
            self._settings.languages,
        )
        if values is not None:
            analyzers = self._settings.analyzers
            if self._automatic_analyzers:
                analyzers = selected_analyzers(values)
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
            self._update(
                replace(
                    self._settings,
                    analyzers=selected_analyzers(self._settings.languages),
                )
            )
            self._automatic_analyzers = True
        elif action == "Choose analyzers":
            self._choose_analyzers()

    def _choose_analyzers(self) -> None:
        choices = {
            name: f"{name} (Python)"
            for name in ("ruff", "flake8", "pylint", "black", "mypy")
        }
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

    def _preview(self) -> dict[str, str] | None:
        if self._settings == self._last_applied:
            self._console.print(
                "These settings were already applied; nothing to repeat."
            )
            return None
        try:
            changes = self._setup.preview(self._settings)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            self._console.print(str(exc), markup=False)
            return None
        self._console.print_json(
            data={
                "changes": changes,
                "install_dependencies": self._install_dependencies,
            }
        )
        if (
            self._confirmed
            or self._questionary.select(
                "Apply these changes and approve this policy?",
                choices=["Return to menu", "Apply"],
                use_jk_keys=False,
            ).ask()
            == "Apply"
        ):
            return changes
        return None
