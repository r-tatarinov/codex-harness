from pathlib import Path
from tempfile import TemporaryDirectory

from codex_harness.checks.analyzers.frontend.node_process import NodeProcess
from codex_harness.checks.analyzers.registry import BUILTIN_ANALYZERS
from codex_harness.checks.analyzers.source_document import SourceDocument
from codex_harness.checks.config.configuration_loader import ConfigurationLoader
from codex_harness.checks.config.quality_config import QualityConfig
from codex_harness.checks.projects.project_policy import ProjectPolicy

from .installation_plan import InstallationPlan
from .shared_toolchain import SharedToolchain


class ToolVerification:
    def __init__(
        self,
        policy: ProjectPolicy,
        loader: ConfigurationLoader,
        process: NodeProcess,
        shared: SharedToolchain,
    ) -> None:
        self._policy = policy
        self._loader = loader
        self._process = process
        self.shared = shared
        self.adapters = tuple(adapter() for adapter in BUILTIN_ANALYZERS)

    def verify(self, plan: InstallationPlan) -> None:
        settings = self._tool_settings(plan)
        self._check_availability(plan)
        if not plan.options.global_scope:
            self._process.prepare_nuxt(settings)
            for name in plan.settings.frontend_analyzers:
                self._process.probe(settings.tools[name])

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
        root = self.shared.root if plan.options.global_scope else self._policy.root
        active = plan.settings.active_analyzers
        for adapter in self.adapters:
            if adapter.name in active and not adapter.available(root):
                raise RuntimeError(
                    f"Missing local dependency for {adapter.name}; run doctor"
                )
