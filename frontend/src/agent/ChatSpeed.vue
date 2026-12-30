<script setup lang="ts">
import { computed } from "vue";
import { t } from "../i18n";
import {
  active,
  conversation,
  defaults,
  fastAvailable,
  turnOptions,
  prompt,
  savingProfile,
  selectedModel,
  thread,
} from "./chat";
import type { ChatSpeed } from "./types";

function speedFor(tier: string | null): ChatSpeed | undefined {
  if (tier === "fast" || tier === "priority") return "fast";
  if (tier === "default" || tier === "standard") return "standard";
  return undefined;
}
const current = computed(() => {
  if (!active.value && turnOptions.value.speed) return turnOptions.value.speed;
  if (!thread.value) return "inherit";
  const saved = speedFor(conversation.value?.serviceTier ?? null);
  return saved === "fast" && !fastAvailable.value ? "standard" : saved;
});
const effective = computed(() => {
  if (current.value !== "inherit") return current.value;
  const tier =
    defaults.value.serviceTier ?? selectedModel.value?.defaultServiceTier;
  return speedFor(tier ?? "default");
});
const fast = computed(() => effective.value === "fast" && fastAvailable.value);
const label = computed(() => {
  if (!effective.value) return "Codex";
  return fast.value ? "Fast" : t("standardSpeed");
});
const description = computed(() => {
  if (!defaults.value.fastEnabled) return t("fastDisabled");
  return fastAvailable.value ? t("fastUsage") : t("fastUnsupported");
});
const options = computed(() => [
  {
    value: "inherit" as const,
    label: t("codexSpeed"),
    icon: "i-lucide-rotate-ccw",
  },
  {
    value: "standard" as const,
    label: t("standardSpeed"),
    icon: "i-lucide-gauge",
  },
  {
    value: "fast" as const,
    label: "Fast",
    icon: "i-lucide-zap",
    disabled: !fastAvailable.value,
    description: description.value,
  },
]);
function select(speed: ChatSpeed): void {
  if (speed === "inherit" && !thread.value) delete prompt.value.speed;
  else prompt.value.speed = speed;
}
</script>

<template>
  <USelect
    v-if="selectedModel"
    :model-value="current"
    :items="options"
    :aria-label="t('chatSpeed')"
    :title="t('chatSpeed')"
    icon="i-lucide-zap"
    size="xs"
    :variant="fast ? 'soft' : 'ghost'"
    :ui="{
      content: 'w-64 max-w-[calc(100vw-1rem)]',
      itemDescription: 'whitespace-normal',
      leadingIcon: fast ? 'text-primary' : 'text-muted',
    }"
    :disabled="active || prompt.sending || savingProfile"
    @update:model-value="select"
    >{{ label }}</USelect
  >
</template>
