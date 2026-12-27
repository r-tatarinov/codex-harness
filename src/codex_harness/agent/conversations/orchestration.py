import asyncio
from dataclasses import replace
from pathlib import Path

from codex_harness.orchestration.model_choice import ModelChoice
from codex_harness.orchestration.model_router import ModelRouter
from codex_harness.orchestration.orchestration_profile import OrchestrationProfile
from codex_harness.orchestration.profile_selection import ProfileSelection
from codex_harness.orchestration.profile_store import ProfileStore
from codex_harness.orchestration.turn_routing import TurnRouting

from .conversation import Conversation
from .model_catalog import ModelCatalog


class Orchestration:
    STORE = ProfileStore
    ROUTER = ModelRouter

    def __init__(self, catalog: ModelCatalog, directory: Path) -> None:
        self.catalog = catalog
        self.store = self.STORE(directory)

    async def prepare(
        self, chat: Conversation, requested: ModelChoice, mode: str, manual: bool
    ) -> tuple[TurnRouting, ModelChoice]:
        route = await self.read(chat.workspace, chat.root, chat.id)
        if (
            not manual
            and route.warning == "noEligibleModel"
            and not route.selection.manual
        ):
            raise ValueError(
                "No coordinator available. Select a model or switch to Codex."
            )
        lead = requested if manual else route.suggest(mode, requested) or requested
        if route.profile and self._single_agent(lead):
            route.delegation = False
            route.warning = "delegationDisabled"
        return route, lead

    async def read(
        self,
        workspace: str,
        root: Path | None,
        thread: str | None,
        preview: str | None = None,
    ) -> TurnRouting:
        selection = await asyncio.to_thread(self.store.load, workspace, thread)
        if preview is not None:
            if thread:
                raise ValueError("Preview is only for a new chat")
            if (
                preview not in {"inherit", "codex"}
                and preview not in selection.profiles
            ):
                raise ValueError("Unknown orchestration profile")
            selection.inherited = selection.selected
            selection.choice = preview
            selection.local = []
        return await self.resolve(selection, root)

    async def resolve(
        self, selection: ProfileSelection, root: Path | None
    ) -> TurnRouting:
        requested = selection.active
        if not requested:
            return TurnRouting(selection)
        await self.catalog.load()
        router = self.ROUTER(self.catalog.models, selection.models)
        resolved = router.resolve(requested)
        if not resolved:
            return TurnRouting(selection, warning="noEligibleModel")
        result = await self.catalog.server.call(
            "config/read", cwd=str(root) if root else None, includeLayers=False
        )
        config = result["config"]
        agents = config.get("agents") or {}
        cap = agents.get("max_concurrent_threads_per_session") or agents.get(
            "max_threads"
        )
        if cap and cap < resolved.parallel:
            resolved = replace(resolved, parallel=cap)
        route = TurnRouting(selection, resolved)
        if requested.roles != resolved.roles:
            route.warning = "adjustedProfile"
        if review := resolved.roles["review"]:
            route.config["review_model"] = review.model
        if self._disabled(config, agents, resolved):
            route.delegation = False
            route.warning = "delegationDisabled"
        else:
            route.config.update(self._agent_options(resolved))
        return route

    async def remember(
        self,
        chat: Conversation,
        route: TurnRouting,
        native: ModelChoice,
        applied: ModelChoice,
        manual: bool,
    ) -> None:
        if not route.selection.active and not route.selection.last:
            return
        try:
            await asyncio.to_thread(
                self.store.remember,
                chat.workspace,
                chat.id,
                route.selection,
                native,
                applied,
                manual,
            )
        except (OSError, ValueError, TypeError, RuntimeError):
            route.warning = "preferenceNotSaved"

    def _disabled(
        self, config: dict, agents: dict, profile: OrchestrationProfile
    ) -> bool:
        features = config.get("features") or {}
        coordinator = profile.lead("default")
        return (
            agents.get("enabled") is False
            or agents.get("max_depth") == 0
            or features.get("multi_agent") is False
            or self._single_agent(coordinator)
        )

    def _single_agent(self, model: ModelChoice) -> bool:
        return (
            self.catalog.models.get(model.model, {}).get("multiAgentVersion")
            == "disabled"
        )

    @staticmethod
    def _agent_options(profile: OrchestrationProfile) -> dict:
        options: dict[str, object] = {
            "agents.max_concurrent_threads_per_session": profile.parallel
        }
        if default := profile.roles["backend"]:
            options["agents.default_subagent_model"] = default.model
            options["agents.default_subagent_reasoning_effort"] = default.effort
        return options
