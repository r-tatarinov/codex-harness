<script setup lang="ts">
import { computed, ref } from "vue";
import { t } from "../../i18n";
import type { Model } from "../types";
import { agentLabel } from "./labels";
import type { ModelChoice } from "./types";

const { role, editable, models, primary, fallback, applied } = defineProps<{
  role: string;
  editable: boolean;
  models: Model[];
  primary: boolean;
  fallback: ModelChoice;
  applied: ModelChoice | null | undefined;
}>();
const choice = defineModel<ModelChoice | null>({ required: true });
const previous = ref<ModelChoice>();
const available = computed(() =>
  models.filter(
    (entry) =>
      (primary || entry.multiAgentVersion !== "disabled") &&
      entry.supportedReasoningEfforts.length,
  ),
);
const model = computed(() =>
  available.value.find((entry) => entry.model === choice.value?.model),
);
const levels = computed(() => efforts(model.value));
const adjusted = computed(
  () =>
    applied &&
    (!model.value || !levels.value.includes(choice.value?.effort ?? "")) &&
    (choice.value?.model !== applied.model ||
      choice.value.effort !== applied.effort),
);
function efforts(entry: Model | undefined): string[] {
  return (
    entry?.supportedReasoningEfforts.map((item) => item.reasoningEffort) ?? []
  );
}
function setModel(id: string): void {
  const entry = available.value.find((item) => item.model === id);
  if (!entry) return;
  const levels = efforts(entry);
  const effort = levels.includes(entry.defaultReasoningEffort)
    ? entry.defaultReasoningEffort
    : levels[0];
  if (effort) choice.value = { model: id, effort };
}
function toggle(enabled: boolean): void {
  if (!enabled) {
    if (choice.value) previous.value = choice.value;
    choice.value = null;
    return;
  }
  if (previous.value) choice.value = previous.value;
  else {
    const next =
      available.value.find((entry) => entry.model === fallback.model) ??
      available.value[0];
    if (next) setModel(next.model);
  }
}
</script>
<template>
  <div
    class="grid items-center gap-x-3 gap-y-2 py-2.5 grid-cols-[minmax(0,1fr)_7rem] sm:grid-cols-[minmax(11rem,1fr)_minmax(10rem,1fr)_8rem]"
  >
    <div class="col-span-2 sm:col-span-1 flex items-center gap-2 min-w-0">
      <USwitch
        v-if="editable && role !== 'coordinator'"
        :model-value="!!choice"
        :disabled="!choice && !available.length"
        :aria-label="agentLabel(role)"
        size="xs"
        @update:model-value="toggle"
      />
      <span
        class="text-sm"
        :class="choice ? 'text-highlighted' : 'text-muted'"
        >{{ agentLabel(role) }}</span
      >
    </div>
    <template v-if="choice">
      <template v-if="editable">
        <USelect
          :model-value="choice.model"
          :items="available"
          :placeholder="choice.model"
          value-key="model"
          label-key="displayName"
          :aria-label="agentLabel(role) + ' · ' + t('modelChat')"
          size="sm"
          class="w-full"
          @update:model-value="setModel"
        />
        <USelect
          v-model="choice.effort"
          :items="levels"
          :placeholder="choice.effort"
          :aria-label="agentLabel(role) + ' · ' + t('reasoning')"
          size="sm"
          class="w-full"
        />
      </template>
      <template v-else>
        <span class="font-mono text-xs truncate">{{
          model?.displayName ?? choice.model
        }}</span>
        <UBadge color="neutral" variant="subtle" class="justify-self-start">{{
          choice.effort
        }}</UBadge>
      </template>
      <span
        v-if="role === 'review'"
        class="col-span-2 sm:col-start-2 text-muted text-xs"
        >{{ t("reviewModelHint") }}</span
      >
      <span
        v-if="adjusted && applied"
        class="col-span-2 sm:col-start-2 text-xs text-warning wrap-anywhere"
        >→ {{ applied.model }} · {{ applied.effort }}</span
      >
    </template>
  </div>
</template>
