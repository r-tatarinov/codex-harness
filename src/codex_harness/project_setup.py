import tomllib
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from .checks.analyzers.frontend.installation import (
    LOCKFILES,
    dependency_plan,
    install_dependencies,
    prepare_nuxt,
    probe,
)
from .checks.analyzers.frontend.process import NodeProcess
from .checks.analyzers.registry import BUILTIN_ANALYZERS
from .checks.analyzers.schema import SourceDocument
from .checks.config.defaults import ENGINEERING_GUIDELINES
from .checks.config.loader import ConfigurationLoader
from .checks.config.schema import QualityConfig
from .checks.locking import FileLock
from .checks.projects.detection import StackDetector
from .checks.projects.files import ProjectFiles
from .checks.projects.parsing import (
    parse_project,
    project_values,
    selected_analyzers,
    validate_project,
)
from .checks.projects.policy import ProjectPolicy
from .checks.projects.schema import RECOMMENDED_ANALYZERS, ProjectSettings
from .checks.storage import AtomicFile
from .hook_registration import HookRegistration
from .installation_schema import (
    InstallationOptions,
    InstallationPlan,
    InstructionAction,
)
from .setup_parsing import (
    configuration_diffs,
    differences,
    instruction_settings,
    instruction_text,
    override_text,
    project_text,
)


class ProjectSetup:
    def __init__(
        self,
        policy: ProjectPolicy,
        hooks: HookRegistration,
        detector: StackDetector,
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
        self._detector = detector
        self._process = process or NodeProcess()
        self._loader = loader or ConfigurationLoader(policy.configuration)
        self._project = policy.project_config
        self._instructions = self.root / "AGENTS.md"

    def settings(
        self, overrides: dict | None = None, *, detected: tuple[str, ...] = ()
    ) -> ProjectSettings:
        if self._project.exists() or self._defaults.enabled:
            return self._policy.load(detected, overrides=overrides)
        values = dict(overrides or {})
        if "languages" not in values:
            values["languages"] = list(detected or self._detector.detect(self.root))
        if "analyzers" not in values:
            values["analyzers"] = list(selected_analyzers(values["languages"]))
        return parse_project(self.root, {"schema_version": 1, **values})

    def recommended(
        self, languages: tuple[str, ...], *, global_scope: bool = False
    ) -> tuple[str, ...]:
        if global_scope:
            return RECOMMENDED_ANALYZERS
        if self._defaults.enabled:
            return selected_analyzers(
                languages, self._defaults.load(self.root).analyzers
            )
        return selected_analyzers(languages)

    def global_settings(self, overrides: dict | None = None) -> ProjectSettings:
        settings = self._defaults.initial(self.root, self._loader.merged_values())
        if not overrides:
            return settings
        values = project_values(settings) | overrides
        return parse_project(
            self.root, {"schema_version": 1, **values}, global_scope=True
        )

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
            return plan
        progress("dependencies")
        updated = self._install(plan, quiet=not approve_installed)
        return updated if approve_installed else None

    def _install(self, plan: InstallationPlan, *, quiet: bool) -> InstallationPlan:
        assert plan.package_manager is not None
        files = ProjectFiles(plan.settings)
        proposed = self._encoded_changes(plan.changes)
        inputs = files.policy_inputs(proposed)
        install_dependencies(
            self.root, plan.package_manager, plan.packages, quiet=quiet
        )
        updated = self.plan(plan.settings, plan.options)
        current = files.policy_inputs(proposed)
        for name in ("package.json", *LOCKFILES.values()):
            inputs.pop(name, None)
            current.pop(name, None)
        if (
            current != inputs
            or updated.previous != plan.previous
            or updated.instruction_warning != plan.instruction_warning
        ):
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
        if not plan.options.global_scope:
            self._check_availability(settings)
            prepare_nuxt(self._process, settings)
            for name in plan.settings.frontend_analyzers:
                probe(self._process, settings.tools[name])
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
        elif text is None and not plan.options.global_scope:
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
            for cls in BUILTIN_ANALYZERS:
                tool = proposed.tools.get(cls.name)
                if tool is not None and tool != original.tools[cls.name]:
                    cls().analyze((document,), tool, baseline=False)

    def _check_availability(self, settings: QualityConfig) -> None:
        for cls in BUILTIN_ANALYZERS:
            if settings.tools[cls.name].enabled and not cls().available(self.root):
                raise RuntimeError(
                    f"Missing local dependency for {cls.name}; run doctor"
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
            files = self._configuration(settings, previous, options.python_config)
            package_manager, packages = dependency_plan(
                settings, options.package_manager, install=options.install_deps
            )
        sources = self._hooks.sources()
        files.update(
            self._hooks.changes(
                settings,
                sources,
                disable=options.disable,
                repair=options.repair,
                inherit=self._defaults.enabled and not options.disable,
            )
        )
        warning = None
        if options.instructions != "keep":
            warning = self._plan_instructions(
                options.instructions, sources, previous, files
            )
        changes = {name: text for name, text in files.items() if previous[name] != text}
        proposed = self._encoded_changes(changes)
        return InstallationPlan(
            settings=settings,
            options=options,
            changes=changes,
            previous=previous,
            diffs=configuration_diffs(previous, changes, self._hooks.scripts),
            digest=(
                None
                if options.disable
                else self._policy.identity(settings, proposed=proposed)
            ),
            packages=packages,
            package_manager=package_manager,
            instruction_warning=warning,
        )

    def _global_plan(
        self, settings: ProjectSettings, options: InstallationOptions
    ) -> InstallationPlan:
        validate_project(settings, global_scope=True)
        hooks = self.global_hooks
        paths = (self._policy.configuration, self._defaults.path, hooks.target)
        previous = {str(path): self._read(path) for path in paths}
        quality, config, _ = map(str, paths)
        text, _ = self._loader.preview(options.python_config or previous[quality])
        files = {
            quality: text,
            config: project_text(settings, previous[config], global_scope=True),
        }
        files.update(
            hooks.changes(settings, hooks.sources(), disable=False, repair=True)
        )
        changes = {name: text for name, text in files.items() if previous[name] != text}
        return InstallationPlan(
            settings=settings,
            options=options,
            changes=changes,
            previous=previous,
            diffs=configuration_diffs(previous, changes, hooks.scripts),
            digest=self._defaults.identity(self._encoded_changes(changes)),
            packages=(),
            package_manager=None,
            instruction_warning=None,
        )

    def _plan_instructions(
        self,
        action: InstructionAction,
        sources: dict[Path, dict],
        previous: dict[str, str | None],
        files: dict[str, str],
    ) -> str | None:
        if self.root in {self._hooks.home, (Path.home() / ".codex").resolve()}:
            raise ValueError("Harness never edits global Codex instructions")
        if action == "install" and (self.root / "AGENTS.override.md").exists():
            return "instructions_override"
        name = str(self._instructions)
        previous[name] = self._read(self._instructions)
        old = previous[name] or ""
        if action == "remove":
            if old:
                files[name] = instruction_text(old, "")
            return None
        limit, fallbacks = instruction_settings(sources)
        if not old.removeprefix("\ufeff").strip() and any(
            (self.root / fallback).is_file() for fallback in fallbacks
        ):
            return "instructions_fallback"
        text = instruction_text(old, ENGINEERING_GUIDELINES.read_text("utf-8"))
        if len(text.encode("utf-8")) > limit:
            return "instructions_limit"
        files[name] = text
        return None

    def _configuration(
        self,
        settings: ProjectSettings,
        previous: dict[str, str | None],
        python_config: str | None,
    ) -> dict[str, str]:
        if self._defaults.enabled:
            return self._overrides(
                settings, previous[str(self._project)], python_config
            )
        name = str(self._policy.configuration)
        text, _ = self._loader.preview(
            previous[name] if python_config is None else python_config
        )
        return {
            name: text,
            str(self._project): project_text(settings, previous[str(self._project)]),
        }

    def _overrides(
        self, settings: ProjectSettings, previous: str | None, python_config: str | None
    ) -> dict[str, str]:
        defaults = self._defaults.resolve(self.root, {}, settings.languages)
        inherited = replace(defaults, languages=self._detector.detect(self.root))
        if python_config is None:
            python = self._policy.python_overrides()
        else:
            python = differences(
                tomllib.loads(python_config), self._loader.merged_values()
            )
        text = override_text(settings, inherited, python, previous)
        return {str(self._project): text} if text is not None else {}

    def _encoded_changes(self, changes: dict[str, str]) -> dict[Path, bytes]:
        encoded = {}
        for name, text in changes.items():
            file = self._file(Path(name))
            encoded[file.path] = file.encoded(text)
        return encoded

    def _write(self, plan: InstallationPlan, progress: Callable[[str], None]) -> None:
        if not plan.options.disable:
            progress("configuration")
        for name, text in plan.changes.items():
            path = Path(name)
            if path in (self._hooks.target, self.global_hooks.target):
                progress("hooks")
            if path == self._instructions:
                progress("instructions")
            self._write_file(path, text, plan.previous[name])

    def _write_file(self, path: Path, text: str, previous: str | None) -> None:
        if self._read(path) != previous:
            raise ValueError(f"File changed after preview: {path}")
        file = self._file(path)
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
        return self._file(path).read_text()

    def _file(self, path: Path) -> AtomicFile:
        return AtomicFile(path, verbatim=path == self._instructions)

    def _approve(
        self, plan: InstallationPlan, progress: Callable[[str], None]
    ) -> str | None:
        if plan.digest is None:
            return None
        progress("verification")
        hooks = self.global_hooks if plan.options.global_scope else self._hooks
        for hook in hooks.inspect(plan.settings):
            if not hook.registered or hook.conflicts:
                raise ValueError(
                    f"{hook.event} changed after preview; inspect it again"
                )
        progress("approval")
        if plan.options.global_scope:
            self._defaults.approve(plan.digest)
        else:
            self._policy.approve(plan.digest)
        return plan.digest
