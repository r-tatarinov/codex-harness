<script setup lang="ts">
import { computed } from "vue";
import { refreshCatalog, state } from "../app";
import { t } from "../i18n";
import { technologies } from "../selection";
import type { Language } from "../types";

const items = computed(() =>
  technologies.value.map(({ value, icon, description }) => ({
    label: t(value),
    value,
    logo: icon,
    description,
  })),
);

async function choose(languages: Language[]): Promise<void> {
  const { settings } = state.draft;
  settings.languages = languages;
  state.draft.install_deps = false;
  if (!languages.includes("nuxt")) settings.prepare_nuxt = false;
  await refreshCatalog(state.automaticAnalyzers);
}
</script>

<template>
  <div class="space-y-4">
    <p class="text-sm text-muted">{{ t("wCheckStack") }}</p>
    <UCheckboxGroup
      :model-value="state.draft.settings.languages"
      :items="items"
      :legend="t('wStack')"
      name="languages"
      variant="table"
      indicator="end"
      size="lg"
      :ui="{ legend: 'sr-only', wrapper: 'min-w-0', container: 'self-center' }"
      :disabled="state.busy"
      @update:model-value="choose"
    >
      <template #label="{ item }">
        <span class="flex flex-wrap items-center gap-2">
          <UIcon :name="item.logo" class="size-4 text-highlighted" />
          {{ item.label }}
          <UBadge
            v-if="state.project.detected.includes(item.value)"
            size="sm"
            color="neutral"
            variant="subtle"
          >
            {{ t("wAutoDetected") }}
          </UBadge>
        </span>
      </template>
    </UCheckboxGroup>
    <p
      v-if="!state.draft.settings.languages.length"
      role="status"
      class="text-sm text-error"
    >
      {{ t("wOneLanguage") }}
    </p>
  </div>
</template>
