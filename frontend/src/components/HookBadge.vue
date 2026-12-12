<script setup lang="ts">
import { computed } from "vue";
import { t } from "../i18n";
import type { Hook } from "../types";

const { hook } = defineProps<{ hook: Hook }>();
const status = computed(() => {
  if (hook.conflicts.length) return "conflicts";
  return hook.registered ? "registered" : "missing";
});
</script>

<template>
  <UBadge
    variant="subtle"
    :color="status === 'registered' ? 'success' : 'warning'"
    >{{ t(status) }}</UBadge
  >
</template>
