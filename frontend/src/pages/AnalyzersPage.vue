<script setup lang="ts">
import { computed, ref } from "vue";
import AnalyzerSelection from "../components/AnalyzerSelection.vue";
import { state } from "../app";
import { t } from "../i18n";
import { purpose, technologyFilters } from "../selection";
import type { Analyzer } from "../types";

const query = ref("");
const technology = ref("all");
const status = ref("all");
const statuses = computed(() => [
  { value: "all", label: t("wAllStates") },
  { value: "selected", label: t("selected") },
  { value: "active", label: t("active") },
  ...(state.draft.global_scope
    ? []
    : [
        { value: "available", label: t("available") },
        { value: "missing", label: t("missing") },
      ]),
  { value: "recommended", label: t("recommended") },
]);

function matchesStatus(tool: Analyzer): boolean {
  switch (status.value) {
    case "selected":
      return state.draft.settings.analyzers.includes(tool.id);
    case "active":
      return (
        state.project.configured &&
        state.project.draft.settings.analyzers.includes(tool.id)
      );
    case "available":
      return tool.available;
    case "missing":
      return !tool.available;
    case "recommended":
      return tool.recommended;
    default:
      return true;
  }
}

const tools = computed(() => {
  const match = query.value.trim().toLowerCase();
  return state.catalog.analyzers.filter(
    (tool) =>
      matchesStatus(tool) &&
      (technology.value === "all" ||
        tool.languages.some((language) => language === technology.value)) &&
      [tool.id, tool.name, purpose(tool), ...Object.keys(tool.dependencies)]
        .join(" ")
        .toLowerCase()
        .includes(match),
  );
});
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-4">
    <p v-if="state.draft.global_scope" class="max-w-prose text-sm text-muted">
      {{ t("globalTools") }}
    </p>
    <div role="search" class="flex flex-wrap gap-2" spellcheck="false">
      <UInput
        v-model="query"
        :aria-label="t('wSearchTools')"
        :placeholder="t('wSearchTools')"
        name="analyzer"
        icon="i-lucide-search"
        type="search"
        class="min-w-40 grow"
      />
      <USelect
        v-model="technology"
        :items="technologyFilters"
        :aria-label="t('wTechnology')"
        class="min-w-32 grow sm:grow-0"
      />
      <USelect
        v-model="status"
        :items="statuses"
        :aria-label="t('status')"
        class="min-w-32 grow sm:grow-0"
      />
    </div>
    <AnalyzerSelection :tools="tools" />
    <UButton
      v-if="!state.draft.global_scope"
      icon="i-lucide-package-check"
      color="neutral"
      variant="outline"
      to="/installation?step=dependencies"
      :label="t('dependencies')"
    />
  </div>
</template>
