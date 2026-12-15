<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { t } from "../i18n";
import {
  dimensions,
  display,
  metrics,
  summarize,
  type Dimension,
  type Metric,
  type Row,
} from "./totals";

const { current, previous, compare, options, metric, describe } = defineProps<{
  current: Row[];
  previous: Row[];
  compare: boolean;
  options: { key: Dimension; label: string }[];
  metric: Metric;
  describe: (key: Dimension, value: string) => string;
}>();
defineEmits<{ select: [value: string] }>();
const detail = defineModel<Dimension>({ required: true });
const page = ref(1);
const ascending = ref(false);
const size = 15;
const groups = computed(() => {
  const values = new Map<string, { current: Row[]; previous: Row[] }>();
  for (const [key, rows] of [
    ["current", current],
    ["previous", previous],
  ] as const) {
    for (const row of rows) {
      const id = row[detail.value];
      const entry = values.get(id) ?? { current: [], previous: [] };
      entry[key].push(row);
      values.set(id, entry);
    }
  }
  return Array.from(values, ([id, group]) => ({
    id,
    label: describe(detail.value, id),
    now: summarize(group.current),
    prior: summarize(group.previous),
  }));
});
const columns = computed(() => {
  const main: { accessorKey: "label" | "prior" | Metric; header: string }[] = [
    { accessorKey: "label", header: t(dimensions[detail.value]) },
    { accessorKey: metric, header: t(metrics[metric]) },
  ];
  if (compare) main.push({ accessorKey: "prior", header: t("previousPeriod") });
  for (const key of [
    "tokens",
    "turns",
    "calls",
    "sessions",
    "duration",
  ] as const) {
    if (key !== metric && !(detail.value === "session" && key === "sessions"))
      main.push({ accessorKey: key, header: t(metrics[key]) });
  }
  return main;
});
const items = computed(() =>
  groups.value
    .toSorted((a, b) => {
      const diff = (a.now[metric] ?? -1) - (b.now[metric] ?? -1);
      return (ascending.value ? diff : -diff) || a.label.localeCompare(b.label);
    })
    .slice((page.value - 1) * size, page.value * size)
    .map((entry) => ({
      id: entry.id,
      label: entry.label,
      prior: display(metric, entry.prior[metric]),
      ...Object.fromEntries(
        columns.value.flatMap(({ accessorKey: key }) =>
          key === "label" || key === "prior"
            ? []
            : [[key, display(key, entry.now[key])]],
        ),
      ),
    })),
);
watch([groups, () => metric, ascending], () => {
  page.value = 1;
});
</script>
<template>
  <section class="space-y-3 border-t border-default pt-4">
    <div class="flex flex-wrap items-center gap-2">
      <h2 class="font-semibold text-highlighted">
        {{ t("breakdown") }}
        <UBadge color="neutral" variant="subtle">{{ groups.length }}</UBadge>
      </h2>
      <USelect
        v-model="detail"
        :items="options.map((item) => ({ label: item.label, value: item.key }))"
        :aria-label="t('breakdown')"
      />
      <UButton
        class="ms-auto"
        :icon="
          ascending
            ? 'i-lucide-arrow-up-narrow-wide'
            : 'i-lucide-arrow-down-wide-narrow'
        "
        variant="ghost"
        color="neutral"
        @click="ascending = !ascending"
        >{{ t("sortUsage") }} · {{ t(metrics[metric]) }}</UButton
      >
    </div>
    <UTable
      :data="items"
      :columns="columns"
      class="tabular-nums"
      :ui="{ th: 'py-2 px-2', td: 'py-2 px-2' }"
    >
      <template #label-cell="{ row }">
        <UButton
          variant="link"
          color="primary"
          :aria-label="
            (detail === 'session' ? t('open') : t('usageDetails')) +
            ' · ' +
            row.original.label
          "
          :label="row.original.label"
          trailing-icon="i-lucide-arrow-up-right"
          class="px-0 max-w-64 text-start"
          :ui="{ label: 'truncate' }"
          @click="$emit('select', row.original.id)"
        />
      </template>
    </UTable>
    <UPagination
      v-if="groups.length > size"
      v-model:page="page"
      :items-per-page="size"
      :total="groups.length"
      :sibling-count="1"
      :show-edges="false"
      size="sm"
      class="justify-center"
    />
  </section>
</template>
