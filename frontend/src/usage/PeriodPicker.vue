<script setup lang="ts">
import { computed, ref } from "vue";
import { parseDate, type DateValue } from "@internationalized/date";
import { t } from "../i18n";
import {
  presets,
  rangeLabel,
  type Dates,
  type Preset,
  type Group,
} from "./period";

const { range, today, previous } = defineProps<{
  range: Dates;
  today: string;
  previous: Dates | undefined;
}>();
const preset = defineModel<Preset | undefined>("preset");
const custom = defineModel<Dates>("custom", { required: true });
const group = defineModel<Group>("group", { required: true });
const compare = defineModel<boolean>("compare", { required: true });
const open = ref(false);
const calendar = computed(() => ({
  start: parseDate(range.start),
  end: parseDate(range.end),
}));
const groups = ["dayGroup", "weekGroup", "monthGroup"] as const;
const intervals = computed(() =>
  groups.map((value) => ({ value, label: t(value) })),
);

function choose(
  dates: { start: DateValue | undefined; end: DateValue | undefined } | null,
): void {
  if (!dates?.start || !dates.end) return;
  custom.value = { start: dates.start.toString(), end: dates.end.toString() };
  preset.value = undefined;
  open.value = false;
}
</script>

<template>
  <div class="space-y-3">
    <div class="flex flex-wrap gap-2 items-center">
      <UPopover v-model:open="open" :content="{ align: 'start' }">
        <UButton
          color="neutral"
          variant="outline"
          icon="i-lucide-calendar-days"
          trailing-icon="i-lucide-chevron-down"
          :aria-label="t('customRange') + ' · ' + rangeLabel(range)"
          >{{ rangeLabel(range) }}</UButton
        >
        <template #content>
          <UCalendar
            class="p-3"
            range
            :model-value="calendar"
            :max-value="parseDate(today)"
            :week-starts-on="1"
            @update:model-value="choose"
          />
        </template>
      </UPopover>
      <div class="flex flex-wrap items-center gap-0.5 max-sm:order-last">
        <UButton
          v-for="key in presets"
          :key="key"
          size="sm"
          :color="preset === key ? 'primary' : 'neutral'"
          :variant="preset === key ? 'soft' : 'ghost'"
          :aria-pressed="key === preset"
          @click="preset = key"
          >{{ t(key) }}</UButton
        >
      </div>
      <USelect
        v-model="group"
        :items="intervals"
        :aria-label="t('intervalLabel')"
        class="ms-auto sm:min-w-28"
      />
    </div>
    <div class="flex flex-wrap gap-x-4 gap-y-2 items-center">
      <USwitch v-model="compare" size="sm" :label="t('comparePeriod')" />
      <span v-if="previous" class="text-xs text-muted">{{
        rangeLabel(previous)
      }}</span>
      <slot />
    </div>
  </div>
</template>
