<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { t } from "../i18n";
import { number } from "./format";
import { columnLabel, type Period } from "./period";
import type { Series } from "./totals";

const {
  series,
  period,
  title,
  format = number,
} = defineProps<{
  series: Series[];
  period: Period;
  title: string;
  format?: (value: number) => string;
}>();
const hidden = ref(new Set<string>());
const categories = computed(() =>
  series.map(({ label }, index) => ({
    key: "s" + index.toString(),
    label,
    color: "var(--ui-chart-" + ((index % 6) + 1).toString() + ")",
  })),
);
watch(
  () => categories.value.map((c) => c.label).join("\n"),
  () => {
    hidden.value.clear();
  },
);
const visible = computed(() =>
  categories.value.filter((c) => !hidden.value.has(c.key)),
);
const rows = computed<Record<string, string | number | null | undefined>[]>(
  () =>
    period.columns.map((column, index) => ({
      date: columnLabel(column),
      ...Object.fromEntries(
        categories.value.map(({ key }, i) => [key, series[i]?.values[index]]),
      ),
    })),
);

function toggle(key: string): void {
  if (hidden.value.has(key)) hidden.value.delete(key);
  else if (visible.value.length > 1) hidden.value.add(key);
}
</script>

<template>
  <div v-if="series.length" class="min-w-0 space-y-3">
    <div v-if="categories.length > 1" class="flex gap-2 flex-wrap">
      <UButton
        v-for="item in categories"
        :key="item.key"
        color="neutral"
        variant="ghost"
        size="sm"
        :aria-pressed="!hidden.has(item.key)"
        :class="{ 'opacity-55 line-through': hidden.has(item.key) }"
        :disabled="visible.length === 1 && !hidden.has(item.key)"
        @click="toggle(item.key)"
      >
        <span
          class="size-2.5 rounded-full"
          :style="{ backgroundColor: item.color }"
        />
        {{ item.label }}
      </UButton>
    </div>
    <UChart
      :type="rows.length === 1 ? 'bar' : 'line'"
      :aria-label="title"
      :data="rows"
      index="date"
      :categories="visible"
      :format="format"
      points
      :transition="false"
      :legend="false"
      :height="230"
    />
  </div>
  <UEmpty
    v-else
    icon="i-lucide-chart-no-axes-combined"
    :title="t('noActivity')"
    :description="t('noActivityHint')"
  />
</template>
