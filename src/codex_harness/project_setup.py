import tomllib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_harness.checks.analyzers.frontend.installation import (
    FrontendDependencies,
    ProjectPackages,
)

from .checks.analyzers.frontend.installation import LOCKFILES
from .checks.analyzers.frontend.process import NodeProcess
from .checks.analyzers.registry import BUILTIN_ANALYZERS
from .checks.analyzers.schema import SourceDocument
from .checks.config.loader import ConfigurationLoader
from .checks.config.schema import QualityConfig
from .checks.locking import FileLock
from .checks.projects.files import ProjectFiles
from .checks.projects.policy import ProjectPolicy
from .checks.projects.schema import ProjectSettings
from .checks.storage import AtomicFile
from .hook_registration import HookRegistration
from .installation_schema import InstallationOptions, InstallationPlan
from .setup_parsing import ConfigurationChanges, ProjectDocument
from .toolchain import SharedToolchain


class ProjectSetup:
    DEPENDENCIES = FrontendDependencies
    FILE = AtomicFile
    PROJECT_FILES = ProjectFiles

    def __init__(
        self,
        policy: ProjectPolicy,
        hooks: HookRegistration,
        process: NodeProcess | None = None,
        *,
        loader: ConfigurationLoader | None = None,
    ) -> None:
        self.root = policy.root
        self._policy = policy
        self._hooks = hooks
        self.global_hooks = HookRegistration(
            self.root, hooks.scripts, global_scope=True
        )
        self._defaults = policy.defaults
        self._process = process or NodeProcess()
        self._loader = loader or ConfigurationLoader(policy.configuration)
        self._parser = policy.parser
        self._document = ProjectDocument(self._parser, self._loader.mapping)
        self._changes = ConfigurationChanges(hooks.definition)
        self._packages = ProjectPackages(self.root)
        self._project = policy.project_config
        self.shared = SharedToolchain()
        self.adapters = tuple(adapter() for adapter in BUILTIN_ANALYZERS)

    def settings(
        self, overrides: dict | None = None, *, detected: tuple[str, ...] = ()
    ) -> ProjectSettings:
        if self._project.exists() or self._defaults.enabled:
            return self._policy.load(detected, overrides=overrides)
        values = dict(overrides or {})
        if "languages" not in values:
            values["languages"] = list(
                detected or self._policy.detector.detect(self.root)
            )
        if "analyzers" not in values:
            values["analyzers"] = list(
                ProjectSettings.selected_analyzers(values["languages"])
            )
        return self._parser.parse_project({"schema_version": 1, **values})

    def recommended(
        self, languages: tuple[str, ...], *, global_scope: bool = False
    ) -> tuple[str, ...]:
        if global_scope and (not self.shared.environment.executable("node")):
            return ProjectSettings.selected_analyzers(set(languages) & {"python"})
        if global_scope:
            return ProjectSettings.selected_analyzers(languages, global_scope=True)
        if self._defaults.enabled:
            return ProjectSettings.selected_analyzers(
                languages, self._defaults.load(self.root).analyzers
            )
        return ProjectSettings.selected_analyzers(languages)

    def global_settings(
        self, overrides: dict | None = None, *, python: dict | None = None
    ) -> ProjectSettings:
        settings = self._defaults.initial(
            self.root,
            self._loader.merged_values() if python is None else python,
            frontend=bool(self.shared.environment.executable("node")),
        )
        if not overrides:
            return settings
        values = settings.values() | overrides
        return self._parser.parse_project(
            {"schema_version": 1, **values}, global_scope=True
        )

    def required_actions(self, plan: InstallationPlan) -> list[str]:
        if plan.options.disable:
            return ["disable"]
        actions = []
        if plan.packages:
            actions.append("packages")
        hooks = self.global_hooks if plan.options.global_scope else self._hooks
        if str(hooks.target) in plan.changes:
            actions.append("hooks")
        if plan.settings.frontend_analyzers or plan.options.python_config is not None:
            actions.append("verify")
        if actions:
            return actions
        try:
            if plan.options.global_scope:
                self._defaults.verify()
                current = self._defaults.load(self.root)
            else:
                current = self._policy.load()
                self._policy.verify(current)
        except (OSError, ValueError, TypeError, KeyError):
            return ["policy"]
        return ["analyzers"] if current.analyzers != plan.settings.analyzers else []

    def apply_plan(
        self,
        plan: InstallationPlan,
        progress: Callable[[str], None] = lambda _: None,
        *,
        approve_installed: bool = False,
    ) -> str | None:
        progress("validation")
        state = self._policy.state_root
        state.mkdir(parents=True, exist_ok=True)
        with FileLock(state / "installation.lock").held():
            prepared = self._prepare(plan, progress, approve_installed)
            if prepared is None:
                return None
            if not prepared.options.disable:
                self._check_tools(prepared)
            self._write(prepared, progress)
            return self._approve(prepared, progress)

    def _prepare(
        self,
        plan: InstallationPlan,
        progress: Callable[[str], None],
        approve_installed: bool,
    ) -> InstallationPlan | None:
        if self.plan(plan.settings, plan.options) != plan:
            raise ValueError("Installation changed after preview; inspect it again")
        if not plan.installs_packages:
            if plan.shared_tools is not None:
                self.shared.verify(plan.settings)
            return plan
        progress("dependencies")
        if plan.shared_tools is not None:
            self.shared.install(quiet=not approve_installed, settings=plan.settings)
            updated = replace(plan, packages=())
        else:
            updated = self._install(plan, quiet=not approve_installed)
        return updated if approve_installed else None

    def _install(self, plan: InstallationPlan, *, quiet: bool) -> InstallationPlan:
        assert plan.package_manager is not None
        files = self.PROJECT_FILES(plan.settings)
        proposed = self._encoded_changes(plan.changes)
        inputs = files.policy_inputs(proposed)
        self._packages.install_dependencies(
            plan.package_manager, plan.packages, quiet=quiet
        )
        updated = self.plan(plan.settings, plan.options)
        current = files.policy_inputs(proposed)
        for name in ("package.json", *LOCKFILES.values()):
            inputs.pop(name, None)
            current.pop(name, None)
        if current != inputs or updated.previous != plan.previous:
            raise ValueError(
                "Configuration changed during installation; inspect it again"
            )
        if updated.packages:
            raise RuntimeError(
                "Package installation did not provide all required dependencies"
            )
        return updated

    def _check_tools(self, plan: InstallationPlan) -> None:
        settings = self._tool_settings(plan)
        self._check_availability(plan)
        if not plan.options.global_scope:
            self._process.prepare_nuxt(settings)
            for name in plan.settings.frontend_analyzers:
                self._process.probe(settings.tools[name])
        if self.plan(plan.settings, plan.options) != plan:
            raise ValueError(
                "Installation changed during verification; inspect it again"
            )

    def _tool_settings(self, plan: InstallationPlan) -> QualityConfig:
        name = str(self._policy.configuration)
        original, quality = self._loader.preview(plan.previous[name])
        text = plan.options.python_config
        if text is not None and text != original:
            _, proposed = self._loader.preview(text)
            self._probe_python(quality, proposed)
            quality = proposed
        elif text is None and (not plan.options.global_scope):
            overrides = self._policy.python_overrides()
            if overrides:
                quality = self._loader.load(read_only=True, overrides=overrides)
        if plan.options.global_scope:
            return quality
        return self._policy.configure(quality, plan.settings)

    def _probe_python(self, original: QualityConfig, proposed: QualityConfig) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "probe.py"
            path.touch()
            document = SourceDocument(path, "", root)
            for adapter in self.adapters:
                tool = proposed.tools.get(adapter.name)
                if tool is not None and tool != original.tools[adapter.name]:
                    adapter.analyze((document,), tool, baseline=False)

    def _check_availability(self, plan: InstallationPlan) -> None:
        root = self.shared.root if plan.options.global_scope else self.root
        active = plan.settings.active_analyzers
        for adapter in self.adapters:
            if adapter.name in active and not adapter.available(root):
                raise RuntimeError(
                    f"Missing local dependency for {adapter.name}; run doctor"
                )

    def plan(
        self, settings: ProjectSettings, options: InstallationOptions
    ) -> InstallationPlan:
        if settings.path != self.root or not self.root.is_dir():
            raise ValueError("Invalid project root")
        if options.global_scope:
            return self._global_plan(settings, options)
        paths = (self._policy.configuration, self._project, self._hooks.target)
        previous = {str(path): self._read(path) for path in paths}
        if self._defaults.enabled:
            self._defaults.verify()
            previous[str(self._defaults.path)] = self._read(self._defaults.path)
        if options.disable:
            settings = self._policy.load()
            files: dict[str, str] = {}
            packages: tuple[str, ...] = ()
            package_manager = None
        else:
            files = self._configuration(settings, previous, options)
            dependencies = self.DEPENDENCIES(settings)
            package_manager, packages = dependencies.dependency_plan(
                options.package_manager, install=options.install_deps
            )
        files.update(
            self._hooks.changes(
                settings,
                self._hooks.sources(),
                disable=options.disable,
                inherit=self._defaults.enabled and (not options.disable),
            )
        )
        changes = {name: text for name, text in files.items() if previous[name] != text}
        proposed = self._encoded_changes(changes)
        digest = None
        if not options.disable:
            digest = self._policy.identity(settings, proposed=proposed)
        return InstallationPlan(
            settings=settings,
            options=options,
            changes=changes,
            previous=previous,
            diffs=self._changes.diffs(previous, changes),
            digest=digest,
            packages=packages,
            package_manager=package_manager,
        )

    def _global_plan(
        self, settings: ProjectSettings, options: InstallationOptions
    ) -> InstallationPlan:
        settings.validate(global_scope=True)
        if not settings.active_analyzers:
            raise ValueError("Choose an analyzer for the enabled languages")
        paths = (
            self._policy.configuration,
            self._defaults.path,
            self.global_hooks.target,
        )
        previous = {str(path): self._read(path) for path in paths}
        quality, config, _ = map(str, paths)
        text, _ = self._loader.preview(options.python_config or previous[quality])
        files = {
            quality: text,
            config: self._document.text(settings, previous[config], global_scope=True),
        }
        files.update(
            self.global_hooks.changes(
                settings, self.global_hooks.sources(), disable=False
            )
        )
        changes = {name: text for name, text in files.items() if previous[name] != text}
        manager, packages = self.shared.dependencies(settings)
        return InstallationPlan(
            settings=settings,
            options=options,
            changes=changes,
            previous=previous,
            diffs=self._changes.diffs(previous, changes),
            digest=self._defaults.identity(self._encoded_changes(changes)),
            packages=packages,
            package_manager=manager,
            shared_tools=self.shared.plan() if manager else None,
        )

    def _configuration(
        self,
        settings: ProjectSettings,
        previous: dict[str, str | None],
        options: InstallationOptions,
    ) -> dict[str, str]:
        python_config = options.python_config
        if self._defaults.enabled:
            return self._overrides(settings, previous[str(self._project)], options)
        name = str(self._policy.configuration)
        text, _ = self._loader.preview(
            previous[name] if python_config is None else python_config
        )
        return {
            name: text,
            str(self._project): self._document.text(
                settings, previous[str(self._project)]
            ),
        }

    def _overrides(
        self,
        settings: ProjectSettings,
        previous: str | None,
        options: InstallationOptions,
    ) -> dict[str, str]:
        python_config = options.python_config
        choices = options.language_overrides
        detected = self._policy.detector.detect(self.root)
        if choices is not None:
            inherited = self._defaults.resolve(
                self.root, {"language_overrides": choices}, detected
            )
            if set(inherited.languages) != set(settings.languages):
                raise ValueError("Project stack changed. Reload the settings.")
        else:
            defaults = self._defaults.resolve(self.root, {}, detected)
            inherited = replace(
                defaults, analyzers=self.recommended(settings.languages)
            )
        if python_config is None:
            python = self._policy.python_overrides()
        else:
            python = self._loader.mapping.differences(
                tomllib.loads(python_config), self._loader.merged_values()
            )
        text = self._document.overrides(settings, inherited, python, previous, choices)
        return {str(self._project): text} if text is not None else {}

    def _write(self, plan: InstallationPlan, progress: Callable[[str], None]) -> None:
        if not plan.options.disable:
            progress("configuration")
        for name, text in plan.changes.items():
            path = Path(name)
            if path in (self._hooks.target, self.global_hooks.target):
                progress("hooks")
            self._write_file(path, text, plan.previous[name])

    def _write_file(self, path: Path, text: str, previous: str | None) -> None:
        if self._read(path) != previous:
            raise ValueError(f"File changed after preview: {path}")
        file = self.FILE(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if previous is not None:
            legacy = (
                path == self._policy.configuration
                and self._loader.preview(previous)[0] != previous
            )
            suffix = ".v0.bak" if legacy else ".bak"
            file.backup_to(path.with_name(path.name + suffix))
        file.write_text(text, exclusive=previous is None)
        if file.read_text() != text:
            raise ValueError(f"Concurrent change to {path}; inspect it again")

    def _read(self, path: Path) -> str | None:
        if path.resolve() != path:
            raise ValueError(f"Symlinked configuration is unsupported: {path}")
        if not path.exists():
            return None
        if not path.is_file():
            raise ValueError(f"Expected a regular file: {path}")
        return path.read_text(encoding="utf-8")

    def _approve(
        self, plan: InstallationPlan, progress: Callable[[str], None]
    ) -> str | None:
        if plan.digest is None:
            return None
        progress("verification")
        hooks = self.global_hooks if plan.options.global_scope else self._hooks
        for hook in hooks.inspect(plan.settings):
            if not hook.registered or hook.conflicts or hook.repairable:
                raise ValueError(
                    f"{hook.event} changed after preview; inspect it again"
                )
        progress("approval")
        if plan.options.global_scope:
            self._defaults.approve(plan.digest)
        else:
            self._policy.approve(plan.digest)
        return plan.digest

    def _encoded_changes(self, changes: dict[str, str]) -> dict[Path, bytes]:
        return {Path(name): self.FILE.encoded(text) for name, text in changes.items()}
