<script setup lang="ts">
import { useMetrics } from "./metrics";
import { bytes } from "./chat";
import { t } from "../i18n";
const { thread } = defineProps<{ thread: string }>();
const { metrics } = useMetrics({ thread }, 5000);
</script>
<template>
  <RouterLink
    v-if="metrics"
    to="/resources"
    class="flex items-center gap-1"
    :title="t('resourceScope')"
    ><UIcon name="i-lucide-activity" />
    <span v-if="metrics.shared">{{ t("sharedServer") }} · </span>
    {{
      metrics.processes.length
        ? bytes(metrics.rss) + " · " + metrics.cpu.toFixed(1) + "% CPU"
        : t("unknownChat")
    }}
    · {{ bytes(metrics.sessions) }}</RouterLink
  >
</template>
