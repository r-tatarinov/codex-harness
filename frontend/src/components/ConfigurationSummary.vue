<script setup lang="ts">
import { computed } from "vue";
import { state } from "../app";
import { t } from "../i18n";
import { stackNames, selected, appliedTools } from "../selection";
import type { Settings } from "../types";

const { settings, applied, globalScope } = defineProps<{
  settings: Settings;
  applied?: boolean;
  globalScope?: boolean;
}>();
const sameStack = computed(() => {
  const detected = state.project.detected;
  return (
    settings.languages.length === detected.length &&
    detected.every((language) => settings.languages.includes(language))
  );
});
</script>

<template>
  <dl class="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[minmax(8rem,auto)_1fr]">
    <dt class="text-muted">{{ globalScope ? t("global") : t("project") }}</dt>
    <dd :class="{ 'font-mono wrap-anywhere': !globalScope }">
      {{ globalScope ? t("trustedScope") : state.project.root }}
    </dd>
    <dt v-if="!globalScope && !applied && !sameStack" class="text-muted">
      {{ t("wAutoDetected") }}
    </dt>
    <dd v-if="!globalScope && !applied && !sameStack">
      {{ stackNames(state.project.detected) }}
    </dd>
    <dt class="text-muted">{{ t("wStack") }}</dt>
    <dd>
      {{ stackNames(settings.languages) || t("disabled") }}
      <UBadge
        v-if="!applied && sameStack"
        color="neutral"
        size="sm"
        variant="subtle"
        class="ms-2"
        >{{ t("wAutoDetected") }}</UBadge
      >
    </dd>
    <dt class="text-muted">{{ t("profile") }}</dt>
    <dd>{{ t(settings.profile) }}</dd>
    <dt class="text-muted">{{ t("analyzers") }}</dt>
    <dd class="font-mono wrap-anywhere">
      {{
        (applied ? appliedTools : selected).map((tool) => tool.id).join(", ") ||
        t("disabled")
      }}
    </dd>
    <dt
      v-if="!globalScope && settings.languages.includes('nuxt')"
      class="text-muted"
    >
      {{ t("wPrepare") }}
    </dt>
    <dd v-if="!globalScope && settings.languages.includes('nuxt')">
      {{ settings.prepare_nuxt ? t("enabled") : t("disabled") }}
    </dd>
    <dt class="text-muted">{{ t("hooks") }}</dt>
    <dd class="flex flex-wrap gap-1">
      <UBadge
        v-for="hook in state.hooks"
        :key="hook.event"
        :color="applied && !hook.registered ? 'warning' : 'neutral'"
        variant="subtle"
        class="font-mono"
      >
        <UIcon
          v-if="applied"
          class="size-3"
          :name="hook.registered ? 'i-lucide-check' : 'i-lucide-triangle-alert'"
        />
        {{ hook.event }}
        <span v-if="applied" class="sr-only">{{
          hook.registered ? t("registered") : t("missing")
        }}</span>
      </UBadge>
    </dd>
  </dl>
</template>
