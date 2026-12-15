<script setup lang="ts">
import { computed } from "vue";
import { refreshCatalog, state } from "../app";
import { t } from "../i18n";
import { technologies, selected } from "../selection";
import type { Language, Draft } from "../types";

type Choice = "default" | "on" | "off";
const settings = computed(() => state.draft.settings);
const hint = computed(() => {
  if (state.draft.global_scope) return t("languageDefaults");
  return inherits.value ? t("languageProject") : t("wCheckStack");
});
const inherits = computed(() => !!state.project.inherited);
const choices = computed(() => [
  { label: t("languageDefault"), value: "default" as const },
  { label: t("languageOn"), value: "on" as const },
  { label: t("languageOff"), value: "off" as const },
]);
const overrides = computed(() => {
  if (state.draft.language_overrides) return state.draft.language_overrides;
  const fixed: NonNullable<Draft["language_overrides"]> = {};
  for (const { value } of technologies.value)
    fixed[value] = settings.value.languages.includes(value);
  return fixed;
});
function choice(language: Language): Choice {
  const value = overrides.value[language];
  if (value === undefined) return "default";
  return value ? "on" : "off";
}
async function setChoice(language: Language, value: Choice): Promise<void> {
  const changes = Object.fromEntries(
    Object.entries(overrides.value).filter(([key]) => key !== language),
  );
  if (value !== "default") changes[language] = value === "on";
  await refreshCatalog(state.automaticAnalyzers, {
    ...state.draft,
    language_overrides: changes,
  });
}
async function reset(): Promise<void> {
  await refreshCatalog(state.automaticAnalyzers, {
    ...state.draft,
    language_overrides: {},
  });
}
async function toggle(language: Language, enabled: boolean): Promise<void> {
  const active = new Set(settings.value.languages);
  if (enabled) active.add(language);
  else active.delete(language);
  const languages = technologies.value
    .map((item) => item.value)
    .filter((item) => active.has(item));
  await refreshCatalog(state.automaticAnalyzers, {
    ...state.draft,
    settings: { ...settings.value, languages },
  });
}
</script>
<template>
  <div class="space-y-4">
    <div class="flex flex-wrap gap-2 justify-between items-center">
      <p class="text-muted max-w-prose">
        {{ hint }}
      </p>
      <UButton
        v-if="inherits && Object.keys(overrides).length"
        :label="t('resetLanguages')"
        icon="i-lucide-rotate-ccw"
        variant="ghost"
        color="neutral"
        :disabled="state.busy"
        loading-auto
        @click="reset"
      />
    </div>
    <div
      class="divide-y divide-default border-y border-default"
      role="group"
      :aria-label="t('checkLanguages')"
    >
      <div
        v-for="{ value, icon, description } in technologies"
        :key="value"
        class="flex items-center justify-between gap-2 sm:gap-3 py-4"
      >
        <div class="flex items-center gap-3 min-w-0">
          <UIcon
            :name="icon"
            class="hidden sm:block size-5 shrink-0 text-muted"
          />
          <div class="min-w-0">
            <div class="flex gap-2 items-center flex-wrap">
              <span class="font-semibold text-highlighted">{{ t(value) }}</span>
              <UBadge
                v-if="state.project.detected.includes(value)"
                color="neutral"
                variant="subtle"
                size="sm"
                >{{ t("wAutoDetected") }}</UBadge
              >
            </div>
            <p class="text-xs text-muted mt-1">{{ description }}</p>
            <ULink
              v-if="
                settings.languages.includes(value) &&
                !selected.some((tool) => tool.languages.includes(value))
              "
              to="/settings?tab=analyzers"
              class="text-xs text-warning underline"
              >{{ t("noLanguageTool") }}</ULink
            >
          </div>
        </div>
        <div
          v-if="inherits"
          class="flex flex-col-reverse sm:flex-row sm:items-center gap-1 sm:gap-3 shrink-0"
        >
          <span
            class="text-xs text-end"
            :class="
              settings.languages.includes(value) ? 'text-primary' : 'text-muted'
            "
            >{{
              settings.languages.includes(value) ? t("enabled") : t("disabled")
            }}</span
          >
          <USelect
            :aria-label="t(value)"
            :items="choices"
            :model-value="choice(value)"
            :disabled="state.busy"
            class="w-40 sm:w-44"
            @update:model-value="setChoice(value, $event)"
          />
        </div>
        <USwitch
          v-else
          :aria-label="t(value)"
          :model-value="settings.languages.includes(value)"
          :disabled="
            state.busy ||
            (settings.languages.length === 1 &&
              settings.languages.includes(value))
          "
          @update:model-value="toggle(value, $event === true)"
        />
      </div>
    </div>
    <template v-if="!selected.length">
      <UAlert
        color="warning"
        variant="subtle"
        icon="i-lucide-triangle-alert"
        :title="settings.languages.length ? t('noActiveTools') : t('noChecks')"
      />
      <UButton
        v-if="settings.languages.length"
        to="/settings?tab=analyzers"
        variant="outline"
        :label="t('analyzers')"
      />
    </template>
  </div>
</template>
