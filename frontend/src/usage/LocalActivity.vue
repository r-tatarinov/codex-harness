<script setup lang="ts">
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { agentLabel } from "../agent/orchestration/labels";
import { archived, select } from "../agent/chat";
import { state } from "../app";
import { t } from "../i18n";
import type { ProjectRef } from "../types";
import {
  dimensions,
  filterKeys,
  display,
  inRange,
  metrics,
  rowsFrom,
  selectRows,
  seriesFor,
  summarize,
  type Dimension,
  type Filters,
  type Metric,
} from "./totals";
import type { Period } from "./period";
import type { UsageSession } from "./types";
import UsageChart from "./UsageChart.vue";
import DetailTable from "./DetailTable.vue";

const { sessions, period, projects } = defineProps<{
  sessions: UsageSession[];
  period: Period;
  projects: ProjectRef[];
}>();
const globalScope = state.project.id === "global";
const router = useRouter();
const filters = ref<Filters>({
  model: [],
  workspace: [],
  effort: [],
  agent: [],
  session: [],
});
const metric = ref<Metric>("tokens");
const split = ref<"total" | Dimension>("total");
const detail = ref<Dimension>("model");
const sources = computed(() => rowsFrom(sessions));
const byId = computed(() => new Map(sessions.map((s) => [s.id, s])));
const options = computed(() => {
  const items = filterKeys.filter((key) => globalScope || key !== "workspace");
  const labels = {
    model: "allModels",
    workspace: "allWorkspaces",
    session: "allSessions",
    effort: "allEfforts",
    agent: "allAgents",
  } as const;
  return items.map((key) => ({
    key,
    placeholder: t(labels[key]),
    label: t(dimensions[key]),
    items: Array.from(
      new Set(sources.value.map((row) => row[key])),
      (value) => ({ label: describe(key, value), value }),
    ).sort((a, b) => a.label.localeCompare(b.label)),
  }));
});
const seriesOptions = computed(() => [
  { label: t("totalLabel"), value: "total" as const },
  ...options.value
    .filter((o) => o.key !== "session")
    .map((o) => ({ label: o.label, value: o.key })),
]);
const rows = computed(() => selectRows(sources.value, filters.value));
const current = computed(() => inRange(rows.value, period));
const previous = computed(() => inRange(rows.value, period, true));
const total = computed(() => summarize(current.value));
const prior = computed(() => summarize(previous.value));
const series = computed(() =>
  seriesFor(
    rows.value,
    period,
    (row) =>
      split.value === "total"
        ? t(metrics[metric.value])
        : describe(split.value, row[split.value]),
    (values) => summarize(values)[metric.value],
  ),
);

function describe(key: Dimension, value: string): string {
  if (key === "workspace") return workspaceLabel(value);
  if (key === "agent") return agentLabel(value.split("/").at(-1) ?? "subagent");
  if (key !== "session") return value || t("unknownChat");
  const entry = byId.value.get(value);
  if (!entry) return value;
  return [
    entry.title,
    value.slice(-8),
    entry.archived ? t("archivedChats") : "",
    entry.unknown ? t("noOwner") : "",
  ]
    .filter(Boolean)
    .join(" · ");
}
function workspaceLabel(value: string): string {
  if (value === "global") return t("generalChat");
  const project = projects.find((p) => p.id === value);
  if (!project) return value;
  return project.name === t("generalChat") ||
    projects.some((p) => p.id !== value && p.name === project.name)
    ? project.root
    : project.name;
}
async function drill(value: string): Promise<void> {
  if (detail.value !== "session") {
    filters.value[detail.value] = [value];
    detail.value = "session";
    return;
  }
  const entry = byId.value.get(value);
  if (!entry) return;
  archived.value = entry.archived;
  select(entry.workspace, entry.id);
  await router.push("/chat");
}
</script>
<template>
  <div class="space-y-5">
    <div class="flex flex-wrap gap-2">
      <USelectMenu
        v-for="o in options"
        :key="o.key"
        v-model="filters[o.key]"
        value-key="value"
        :items="o.items"
        multiple
        :aria-label="o.label"
        :placeholder="o.placeholder"
        :search-input="{ placeholder: t('search') }"
        class="max-w-full flex-1 min-w-36"
        :ui="{ content: 'max-w-[min(24rem,90vw)]' }"
      />
      <UTooltip :text="t('filterClear')">
        <UButton
          icon="i-lucide-funnel-x"
          :aria-label="t('filterClear')"
          color="neutral"
          variant="outline"
          :disabled="!options.some((o) => filters[o.key].length)"
          @click="
            filters = {
              model: [],
              workspace: [],
              effort: [],
              session: [],
              agent: [],
            }
          "
        />
      </UTooltip>
    </div>
    <div
      class="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-5 border-y border-default py-2 gap-1"
    >
      <button
        v-for="(label, key) in metrics"
        :key="key"
        class="rounded-md py-2 px-3 text-start cursor-pointer hover:bg-elevated/60 focus-visible:outline-primary"
        :class="
          metric === key ? 'bg-primary/8 text-primary' : 'text-highlighted'
        "
        :aria-pressed="metric === key"
        @click="metric = key"
      >
        <span
          class="text-xs"
          :class="metric === key ? 'text-primary' : 'text-muted'"
          >{{ t(label) }}</span
        >
        <strong
          class="block text-base font-semibold tabular-nums wrap-anywhere"
          >{{ display(key, total[key]) }}</strong
        >
        <span
          v-if="period.previous"
          class="block text-xs text-muted tabular-nums"
          :title="t('previousPeriod')"
          ><span class="sr-only">{{ t("previousPeriod") }}</span
          >{{ display(key, prior[key]) }}</span
        >
      </button>
    </div>
    <section class="space-y-3">
      <header class="flex justify-between items-center flex-wrap gap-2">
        <h2 class="font-semibold text-highlighted">{{ t(metrics[metric]) }}</h2>
        <label class="inline-flex items-center gap-2 text-muted"
          >{{ t("seriesLabel")
          }}<USelect v-model="split" :items="seriesOptions" class="min-w-32"
        /></label>
      </header>
      <UsageChart
        :period="period"
        :title="t(metrics[metric])"
        :series="series"
        :format="(value) => display(metric, value)"
      />
    </section>
    <div class="text-xs text-muted leading-relaxed">
      <p>{{ t("localCoverage") }} {{ t("localTime") }}.</p>
      <p>{{ t("turnsHelp") }}</p>
    </div>
    <DetailTable
      v-if="current.length || previous.length"
      v-model="detail"
      :current="current"
      :previous="previous"
      :compare="!!period.previous"
      :describe="describe"
      :options="options"
      :metric="metric"
      @select="drill"
    />
  </div>
</template>
