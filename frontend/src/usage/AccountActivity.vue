<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { t } from "../i18n";
import { interval, elapsed, number } from "./format";
import type { AccountUsage, Snapshot } from "./types";
import { columnLabel, type Period } from "./period";
import { seriesFor } from "./totals";
import UsageChart from "./UsageChart.vue";

const { data, limits, period } = defineProps<{
  data: AccountUsage | null;
  limits: Snapshot[] | null;
  period: Period;
}>();
const measures = ["limitsHistory", "creditHistory"] as const;
const metric = ref<(typeof measures)[number]>("limitsHistory");
const title = computed(() => t(limits ? metric.value : "totalTokens"));
const page = ref(1);
const size = 15;

const periodTotals = computed(() => {
  const totals: { title: string; value: string }[] = [];
  if (!data?.dailyUsageBuckets?.length) return totals;
  for (const previous of period.previous ? [false, true] : [false]) {
    const days = data.dailyUsageBuckets.filter(
      (day) => period.days.get(day.startDate)?.previous === previous,
    );
    const total = days.length
      ? days.reduce((sum, day) => sum + day.tokens, 0)
      : null;
    totals.push({
      title: t(previous ? "previousPeriod" : "currentPeriod"),
      value: number(total),
    });
  }
  return totals;
});
const summary = computed(() => {
  const value = data?.summary;
  if (!value) return [];
  return [
    { title: t("totalLifetime"), value: number(value.lifetimeTokens) },
    { title: t("peakDaily"), value: number(value.peakDailyTokens) },
    {
      title: t("longestTurn"),
      value: elapsed(
        value.longestRunningTurnSec === null
          ? null
          : value.longestRunningTurnSec * 1000,
      ),
    },
    { title: t("streak"), value: number(value.currentStreakDays) },
    { title: t("bestStreak"), value: number(value.longestStreakDays) },
  ];
});
const series = computed(() => {
  if (!limits) {
    const rows =
      data?.dailyUsageBuckets?.map((item) => ({
        day: item.startDate,
        tokens: item.tokens,
      })) ?? [];
    return seriesFor(
      rows,
      period,
      () => title.value,
      (entries) => entries.reduce((sum, item) => sum + item.tokens, 0),
    );
  }
  const percent = metric.value === "limitsHistory";
  const items = limits.filter((s) =>
    percent ? s.percent !== undefined : s.balance !== undefined,
  );
  return seriesFor(
    items,
    period,
    (snapshot) =>
      snapshot.minutes
        ? snapshot.meter + " · " + interval(snapshot.minutes)
        : snapshot.meter,
    (entries) => {
      const last = entries.reduce((a, b) => (a.time > b.time ? a : b));
      if (percent) return last.percent ?? null;
      const balance = Number(last.balance);
      return last.balance?.trim() && Number.isFinite(balance) ? balance : null;
    },
  );
});
const columns = computed(() => [
  { accessorKey: "dates", header: t("period") },
  ...series.value.map((s, i) => ({
    accessorKey: "s" + i.toString(),
    header: s.label,
  })),
]);
const details = computed(() =>
  period.columns
    .map((column, i) => ({
      dates: columnLabel(column),
      ...Object.fromEntries(
        series.value.map((s, j) => [
          "s" + j.toString(),
          format(s.values[i] ?? null),
        ]),
      ),
    }))
    .reverse(),
);
function format(value: number | null): string {
  if (value !== null && limits && metric.value === "limitsHistory")
    return number(value) + "%";
  return number(value);
}
watch(series, () => {
  page.value = 1;
});
</script>
<template>
  <section class="space-y-4">
    <p class="text-muted">
      {{ t(limits ? "observedHistory" : "accountHint") }}
    </p>
    <div
      v-if="summary.length"
      class="grid gap-3 bg-elevated/50 rounded-lg px-4 py-3 grid-cols-2 sm:grid-cols-3 xl:grid-cols-5"
    >
      <div v-for="stat in summary" :key="stat.title">
        <p class="text-xs text-muted">{{ stat.title }}</p>
        <p
          class="text-lg text-highlighted font-semibold tabular-nums wrap-anywhere"
        >
          {{ stat.value }}
        </p>
      </div>
    </div>
    <div class="flex flex-wrap gap-2 items-center justify-between">
      <h2 class="font-semibold text-highlighted">{{ title }}</h2>
      <p
        v-for="stat in periodTotals"
        :key="stat.title"
        class="flex items-center gap-2 text-muted text-xs"
      >
        {{ stat.title }}
        <strong class="tabular-nums text-highlighted text-sm">{{
          stat.value
        }}</strong>
      </p>
      <USelect
        v-if="limits"
        v-model="metric"
        :items="measures.map((value) => ({ value, label: t(value) }))"
        :aria-label="t('chartMetric')"
      />
    </div>
    <UAlert
      v-if="!limits && !data?.dailyUsageBuckets"
      :title="t('noUsage')"
      variant="subtle"
      color="neutral"
    />
    <UsageChart
      v-else
      :series="series"
      :period="period"
      :title="title"
      :format="format"
    />
    <template v-if="series.length">
      <UTable
        :data="details.slice((page - 1) * size, page * size)"
        :columns="columns"
        class="tabular-nums"
        :ui="{ th: 'px-2 py-2', td: 'px-2 py-2' }"
      />
      <UPagination
        v-if="details.length > size"
        v-model:page="page"
        :items-per-page="size"
        :total="details.length"
        :show-edges="false"
        :sibling-count="1"
        size="sm"
        class="justify-center"
      />
    </template>
  </section>
</template>
