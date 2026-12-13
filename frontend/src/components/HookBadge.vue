<script setup lang="ts">
import { computed } from "vue";
import type { BadgeProps } from "@nuxt/ui";
import { state } from "../app";
import { t } from "../i18n";
import type { Hook } from "../types";

const { hook } = defineProps<{ hook: Hook }>();
const badge = computed<BadgeProps>(() => {
  if (hook.conflicts.length) return { label: t("conflicts"), color: "warning" };
  if (hook.repairable) return { label: t("timeoutUpdate"), color: "neutral" };
  if (hook.registered) return { label: t("registered"), color: "success" };
  if (state.project.configured)
    return { label: t("missing"), color: "warning" };
  return { label: t("addOnSetup"), color: "neutral" };
});
</script>

<template>
  <UBadge v-bind="badge" variant="subtle" />
</template>
