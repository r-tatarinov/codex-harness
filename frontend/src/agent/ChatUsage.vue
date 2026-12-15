<script setup lang="ts">
import { computed } from "vue";
import { state } from "../app";
import { t } from "../i18n";
import { windows, interval, remaining, moment } from "../usage/format";
import { conversation, info } from "./chat";

const usage = computed(() => conversation.value?.usage);
const limits = computed(() => windows(info.value?.limits));
</script>
<template>
  <div
    v-if="limits.length || usage"
    class="flex flex-wrap justify-end gap-3 text-xs text-muted mt-1"
  >
    <span v-if="usage?.total"
      >{{ usage.total.totalTokens.toLocaleString() }} {{ t("tokens") }}</span
    >
    <span v-if="usage?.last && usage.modelContextWindow"
      >{{ t("contextChat") }}
      {{
        Math.round((100 * usage.last.totalTokens) / usage.modelContextWindow)
      }}%</span
    >
    <UPopover v-if="limits.length">
      <button
        class="inline-flex items-center gap-2 hover:text-primary cursor-pointer"
        :aria-label="t('quotaShared')"
      >
        <UIcon name="i-lucide-gauge" />
        <span>{{ t("remaining") }}</span>
        <span
          v-for="(limit, index) in limits"
          :key="index"
          class="tabular-nums"
          :class="{ 'text-warning': remaining(limit) <= 10 }"
          >{{ interval(limit.windowDurationMins) }} ·
          {{ remaining(limit) }}%</span
        >
      </button>
      <template #content>
        <div class="p-3 text-sm space-y-3">
          <strong>{{ t("quotaShared") }}</strong>
          <div v-for="(limit, index) in limits" :key="index">
            {{ interval(limit.windowDurationMins) }} · {{ remaining(limit) }}%
            {{ t("remaining") }}
            <p v-if="limit.resetsAt" class="text-xs text-muted">
              {{ t("resetTime") }} · {{ moment(limit.resetsAt) }}
            </p>
          </div>
          <UButton
            v-if="state.project.id === 'global'"
            to="/billing"
            color="neutral"
            size="sm"
            variant="outline"
            >{{ t("billing") }}</UButton
          >
        </div>
      </template>
    </UPopover>
  </div>
</template>
