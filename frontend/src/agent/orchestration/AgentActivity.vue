<script setup lang="ts">
import { computed } from "vue";
import { t } from "../../i18n";
import { elapsed, number } from "../../usage/format";
import { conversation, profileView } from "../chat";
import { agentLabel, agentName } from "./labels";
import type { AgentNode } from "./types";

const turn = computed(() => conversation.value?.orchestration);
const actual = computed(
  () => conversation.value?.routing?.toModel ?? conversation.value?.model,
);
const nodes = computed(() => conversation.value?.agents ?? []);
const tree = computed(() => {
  const result: { agent: AgentNode; level: number }[] = [];
  const byId = new Map(nodes.value.map((agent) => [agent.id, agent]));
  const seen = new Set<string>();
  function add(agent: AgentNode): void {
    if (seen.has(agent.id)) return;
    seen.add(agent.id);
    const parent = byId.get(agent.parent);
    if (parent) add(parent);
    const owner = result.find((row) => row.agent.id === agent.parent);
    result.push({ agent, level: owner ? owner.level + 1 : 0 });
  }
  for (const agent of nodes.value) add(agent);
  return result;
});
</script>
<template>
  <details
    v-if="turn || tree.length"
    class="group mb-2 rounded-md border border-default text-xs text-muted"
  >
    <summary
      class="flex gap-2 items-center px-2.5 py-2 cursor-pointer list-none hover:text-highlighted"
    >
      <UIcon name="i-lucide-network" class="shrink-0 text-primary" />
      <span class="font-medium text-highlighted truncate">{{
        turn?.name ?? t("executionTree")
      }}</span>
      <span class="truncate">{{ actual }} · {{ conversation?.effort }}</span>
      <UBadge
        v-if="tree.length"
        size="sm"
        variant="subtle"
        color="neutral"
        class="ms-auto"
        >{{ t("delegatedRoles") }} · {{ tree.length }}</UBadge
      >
      <UIcon
        name="i-lucide-chevron-down"
        class="shrink-0 group-open:rotate-180"
        :class="{ 'ms-auto': !tree.length }"
      />
    </summary>
    <div
      class="border-t border-default p-3 max-h-[28dvh] overflow-y-auto space-y-2"
    >
      <p v-if="turn" class="flex gap-2 flex-wrap">
        <strong class="text-highlighted">{{ t("role_coordinator") }}</strong>
        <span
          >{{ t("requestedModel") }} · {{ turn.requested.model }} ·
          {{ turn.requested.effort }}</span
        >
        <span v-if="turn.manual">{{ t("pinnedModel") }}</span>
      </p>
      <p
        v-if="turn?.warning && turn.warning !== profileView?.warning"
        class="text-warning"
      >
        {{ t(turn.warning) }}
      </p>
      <div
        v-for="{ agent, level } in tree"
        :key="agent.id"
        class="border-s-2 border-accented ps-3 space-y-1.5"
        :style="{ marginInlineStart: Math.min(level, 4) * 12 + 'px' }"
      >
        <div class="flex flex-wrap gap-2 items-center">
          <strong class="text-highlighted wrap-anywhere">{{
            agentName(agent)
          }}</strong>
          <span v-if="agent.name && agent.role">{{ agent.name }}</span>
          <UBadge
            size="sm"
            :color="agent.status === 'completed' ? 'success' : 'neutral'"
            variant="subtle"
            >{{ agentLabel(agent.status, "roleState_") }}</UBadge
          >
          <span v-if="agent.duration != null">{{
            elapsed(agent.duration)
          }}</span>
          <span v-if="agent.tokens != null"
            >{{ number(agent.tokens) }} {{ t("tokens") }}</span
          >
        </div>
        <p v-if="agent.model">
          {{ t("reportedModel") }} · {{ agent.model }} {{ agent.effort }}
        </p>
        <p
          v-if="
            agent.requested &&
            (agent.requested !== agent.model ||
              agent.requestedEffort !== agent.effort)
          "
        >
          {{ t("requestedModel") }} · {{ agent.requested }}
          {{ agent.requestedEffort }}
        </p>
        <p v-if="agent.task" class="whitespace-pre-wrap wrap-anywhere">
          {{ t("assignedTask") }} · {{ agent.task }}
        </p>
        <p
          v-if="agent.result"
          class="whitespace-pre-wrap wrap-anywhere text-toned"
        >
          {{ t("agentResult") }} · {{ agent.result }}
        </p>
      </div>
    </div>
  </details>
</template>
