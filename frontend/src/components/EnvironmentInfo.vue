<script setup lang="ts">
import { computed } from "vue";
import { state } from "../app";
import { locale, t } from "../i18n";
import CheckList from "./CheckList.vue";

const instructions = computed(() => [
  { value: "keep" as const, label: t("wInstructionsKeep") },
  {
    value: "install" as const,
    label: t("wInstructionsInstall"),
    description: t("wInstructionsHint"),
  },
  { value: "remove" as const, label: t("wInstructionsRemove") },
]);

const rows = computed(() => {
  const project = state.project;
  return [
    project.draft.global_scope
      ? [t("scope"), t("trustedScope")]
      : [t("project"), project.root],
    [t("wSystem"), project.system],
    ["Codex Harness", project.version],
    ["Python", project.python_version],
    [t("wInterpreter"), project.executable],
    ["Node.js", project.node ?? t("missing")],
    [t("wManagers"), project.managers.join(", ") || t("missing")],
  ];
});
</script>

<template>
  <div class="space-y-5">
    <p class="text-sm text-muted">{{ t("wDraft") }}</p>
    <dl class="divide-y divide-default text-sm">
      <div
        v-for="[name, value] in rows"
        :key="name"
        class="grid gap-1 py-2 sm:grid-cols-3 sm:gap-4"
      >
        <dt class="text-muted">{{ name }}</dt>
        <dd class="font-mono text-highlighted sm:col-span-2 wrap-anywhere">
          {{ value }}
        </dd>
      </div>
      <div class="grid items-center gap-1 py-2 sm:grid-cols-3 sm:gap-4">
        <dt class="text-muted">{{ t("wConfiguration") }}</dt>
        <dd class="flex flex-wrap items-center gap-2 sm:col-span-2">
          <UBadge
            variant="subtle"
            :color="state.project.configured ? 'primary' : 'neutral'"
          >
            {{ state.project.configured ? t("wConfigured") : t("wNew") }}
          </UBadge>
          <span
            v-if="state.project.inherited && !state.project.standalone"
            class="text-muted"
          >
            {{ t("inherited") }}
          </span>
          <code v-else-if="state.project.configured" class="wrap-anywhere">{{
            state.draft.global_scope
              ? "~/.codex/harness/config/global.toml"
              : ".codex/harness.toml"
          }}</code>
        </dd>
      </div>
    </dl>
    <p v-if="!state.project.node" class="text-sm text-muted">
      {{ t("wNodeOptional") }}
    </p>
    <div v-if="state.project.inherited" class="space-y-2 text-sm text-muted">
      <p>
        {{ state.project.standalone ? t("standaloneHint") : t("overrideHint") }}
      </p>
      <p v-if="state.project.overrides.length">
        {{ t("overrides") }} ·
        <code class="wrap-anywhere">{{
          state.project.overrides.join(", ")
        }}</code>
      </p>
    </div>
    <URadioGroup
      v-if="!state.draft.global_scope"
      :key="locale"
      v-model="state.draft.instructions"
      name="instructions"
      :legend="t('wInstructions')"
      :items="instructions"
      :disabled="state.busy"
    />
    <CheckList
      v-if="state.project.checks.length"
      :checks="state.project.checks"
    />
  </div>
</template>
