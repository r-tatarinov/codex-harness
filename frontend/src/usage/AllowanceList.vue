<script setup lang="ts">
import { computed } from "vue";
import { t } from "../i18n";
import type { AccountInfo } from "./types";
import { elapsed, interval, moment, remaining, windows } from "./format";

const { limits, now } = defineProps<{
  now: Date;
  limits: NonNullable<AccountInfo["limits"]>;
}>();

const meters = computed(() => {
  const values = limits.rateLimitsByLimitId;
  if (values && Object.keys(values).length) return Object.entries(values);
  return [[limits.rateLimits.limitId ?? "Codex", limits.rateLimits] as const];
});
function countdown(timestamp: number): string {
  const ms = timestamp * 1000 - now.getTime();
  return ms <= 0 ? t("waitingReset") : elapsed(ms);
}
</script>

<template>
  <section class="space-y-4">
    <h2 class="font-semibold text-highlighted">{{ t("allowanceTitle") }}</h2>
    <UAlert
      v-if="limits.ordinaryUsageAllowed === false"
      color="warning"
      variant="subtle"
      :title="t('allowanceBlocked')"
    />
    <section v-for="[key, meter] in meters" :key="key" class="space-y-4">
      <h3 v-if="meters.length > 1 || meter.limitName" class="font-medium">
        {{ meter.limitName ?? meter.normalModelSlug ?? key }}
      </h3>
      <p v-if="!windows(meter).length" class="text-muted">{{ t("noUsage") }}</p>
      <div
        v-for="(limit, index) in windows(meter)"
        :key="index"
        class="grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto] items-center sm:gap-8"
      >
        <div class="space-y-2">
          <div class="flex flex-wrap gap-2 items-baseline">
            <span class="font-medium text-highlighted">{{
              interval(limit.windowDurationMins)
            }}</span>
            <span class="text-xs text-muted"
              >{{ limit.usedPercent }}% {{ t("usedLimit") }}</span
            >
            <span class="ms-auto font-medium tabular-nums"
              >{{ remaining(limit) }}% {{ t("remaining") }}</span
            >
          </div>
          <UProgress
            :model-value="remaining(limit)"
            :color="remaining(limit) <= 10 ? 'warning' : 'primary'"
            :aria-label="
              interval(limit.windowDurationMins) + ' · ' + t('remaining')
            "
          />
        </div>
        <div v-if="limit.resetsAt" class="sm:text-end text-xs sm:min-w-56">
          <p class="text-muted">
            {{ t("resetTime") }} · {{ moment(limit.resetsAt) }}
          </p>
          <span class="font-mono text-default">{{
            countdown(limit.resetsAt)
          }}</span>
        </div>
      </div>
      <p
        v-if="meter.rateLimitReachedType"
        class="text-warning font-mono wrap-anywhere"
      >
        {{ meter.rateLimitReachedType }}
      </p>
      <div
        v-if="meter.individualLimit"
        class="flex flex-wrap justify-between gap-2"
      >
        <span>{{ t("spendLimit") }}</span>
        <span class="tabular-nums">
          {{ meter.individualLimit.used }} /
          {{
            meter.individualLimit.limit === "unlimited"
              ? t("unlimited")
              : meter.individualLimit.limit
          }}
          {{ meter.individualLimit.unit }}
          <span v-if="meter.individualLimit.limit !== 'unlimited'">
            · {{ meter.individualLimit.remainingPercent }}%
            {{ t("remaining") }}</span
          >
        </span>
        <div class="sm:text-end text-xs">
          <p class="text-muted">
            {{ t("resetTime") }} · {{ moment(meter.individualLimit.resetsAt) }}
          </p>
          <span class="font-mono">{{
            countdown(meter.individualLimit.resetsAt)
          }}</span>
        </div>
      </div>
      <p v-if="meter.spendControlReached" class="text-warning">
        {{ t("spendReached") }}
      </p>
    </section>
  </section>
</template>
