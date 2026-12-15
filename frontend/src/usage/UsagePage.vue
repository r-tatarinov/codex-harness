<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from "vue";
import { useMediaQuery } from "@vueuse/core";
import { useRoute, useRouter } from "vue-router";
import { getLocalTimeZone, today } from "@internationalized/date";
import { request, streamLines } from "../api";
import { state } from "../app";
import { t } from "../i18n";
import type { ProjectRef } from "../types";
import type { AccountUsage, UsageReport } from "./types";
import {
  quickDates,
  timeline,
  type Preset,
  type Group,
  type Dates,
} from "./period";
import PeriodPicker from "./PeriodPicker.vue";
import LocalActivity from "./LocalActivity.vue";
import AccountActivity from "./AccountActivity.vue";

const compact = useMediaQuery("(max-width: 720px)");
const route = useRoute();
const router = useRouter();
const globalScope = state.project.id === "global";
const tabs = computed(() => [
  { label: t("localActivity"), value: "local" },
  { label: t("accountActivity"), value: "account" },
  { label: t("allowanceHistory"), value: "limits" },
]);
const view = computed(() => {
  const choice = route.query.view;
  if (globalScope && (choice === "account" || choice === "limits"))
    return choice;
  return "local";
});
async function show(key: string | number): Promise<void> {
  await router.replace({ query: key === "local" ? {} : { view: key } });
}
const report = shallowRef<UsageReport>();
const projects = shallowRef<ProjectRef[]>([]);
const account = shallowRef<AccountUsage | null>();
const includeUnknown = ref(false);
const progress = ref<{ total: number; processed: number }>();
const busy = ref(false);
const error = ref(false);
let reading: AbortController | undefined;
const preset = ref<Preset | undefined>("last30");
const group = ref<Group>("dayGroup");
const compare = ref(false);
const date = computed(
  () => report.value?.today ?? today(getLocalTimeZone()).toString(),
);
const custom = ref<Dates>({ start: date.value, end: date.value });
const days = computed(() => {
  if (view.value === "account")
    return account.value?.dailyUsageBuckets?.map((b) => b.startDate);
  if (view.value === "limits")
    return report.value?.limits.map((snapshot) => snapshot.day);
  return report.value?.sessions.flatMap((s) => s.rows.map((r) => r.day));
});
const earliest = computed(
  () =>
    days.value?.reduce(
      (start, day) => (day < start ? day : start),
      date.value,
    ) ?? date.value,
);
const period = computed(() => {
  const range = preset.value
    ? quickDates(preset.value, date.value, earliest.value)
    : custom.value;
  return timeline(range, group.value, compare.value);
});
type Update = { report: UsageReport } | { processed: number; total: number };
function validUpdate(value: unknown): value is Update {
  return (
    !!value &&
    typeof value === "object" &&
    ("report" in value || ("processed" in value && "total" in value))
  );
}
async function local(signal: AbortSignal): Promise<void> {
  if (globalScope) {
    const entries = await request("/projects");
    if (signal.aborted) return;
    projects.value = entries;
  }
  for await (const line of streamLines(
    "/usage/report",
    { include_unknown: includeUnknown.value },
    signal,
  )) {
    if (signal.aborted) return;
    const message: unknown = JSON.parse(line);
    if (!validUpdate(message)) throw new Error(t("readFailed"));
    if ("report" in message) {
      report.value = message.report;
      return;
    }
    progress.value = message;
  }
  if (!signal.aborted) throw new Error(t("readFailed"));
}
async function refresh(): Promise<void> {
  reading?.abort();
  reading = new AbortController();
  const { signal } = reading;
  busy.value = true;
  error.value = false;
  progress.value = undefined;
  try {
    if (view.value !== "account") await local(signal);
    else {
      const result = await request("/account/usage");
      if (!signal.aborted) account.value = result;
    }
  } catch {
    if (signal.aborted) return;
    error.value = true;
    if (view.value === "account") account.value = undefined;
    else report.value = undefined;
  } finally {
    if (!signal.aborted) busy.value = false;
  }
}
watch(
  view,
  async () => {
    error.value = false;
    if (view.value === "account" ? account.value === undefined : !report.value)
      await refresh();
    else {
      reading?.abort();
      busy.value = false;
    }
  },
  { immediate: true },
);
watch(includeUnknown, () => {
  report.value = undefined;
  return refresh();
});
onBeforeUnmount(() => reading?.abort());
</script>
<template>
  <div class="mx-auto max-w-[90rem] text-sm space-y-3 sm:space-y-5">
    <header class="flex flex-wrap justify-between gap-3 items-center">
      <USelect
        v-if="globalScope && compact"
        :model-value="view"
        :items="tabs"
        :aria-label="t('usage')"
        class="min-w-0 flex-1"
        @update:model-value="show"
      />
      <UTabs
        v-else-if="globalScope"
        :model-value="view"
        :items="tabs"
        :content="false"
        variant="link"
        class="min-w-0 max-w-full"
        :ui="{
          list: 'justify-start',
          trigger: 'shrink-0 grow-0 px-3',
        }"
        @update:model-value="show"
      />
      <h1 v-else class="text-base font-semibold text-highlighted wrap-anywhere">
        {{ state.project.name }}
      </h1>
      <UButton
        icon="i-lucide-refresh-cw"
        variant="outline"
        color="neutral"
        :loading="busy"
        :aria-label="t('refresh')"
        @click="refresh"
        ><span class="max-sm:sr-only">{{ t("refresh") }}</span></UButton
      >
    </header>
    <div v-if="busy" role="status" class="space-y-3">
      <p>
        {{ t(view === "account" ? "accountActivity" : "readSessions")
        }}<span v-if="progress">
          · {{ progress.processed }} / {{ progress.total }}</span
        >
      </p>
      <UProgress
        :model-value="progress?.processed ?? null"
        :max="progress?.total || 1"
        :aria-label="t('usage')"
      />
    </div>
    <UAlert
      v-else-if="error"
      :title="t('readFailed')"
      color="error"
      variant="subtle"
    />
    <div v-if="!error" v-show="!busy" class="space-y-3 sm:space-y-5">
      <PeriodPicker
        v-model:preset="preset"
        v-model:group="group"
        v-model:compare="compare"
        v-model:custom="custom"
        :range="period.range"
        :previous="period.previous"
        :today="date"
      >
        <USwitch
          v-if="
            view === 'local' && report && (report.unknown || includeUnknown)
          "
          v-model="includeUnknown"
          size="sm"
          :label="t('includeUnknown') + ' · ' + report.unknown.toString()"
        />
      </PeriodPicker>
      <AccountActivity
        v-if="view === 'account'"
        :period="period"
        :data="account ?? null"
        :limits="null"
      />
      <template v-else-if="report">
        <UAlert
          v-if="!report.identified"
          color="warning"
          variant="subtle"
          :title="t('noIdentity')"
        />
        <UAlert
          v-if="report.skipped || report.partial"
          variant="soft"
          color="warning"
          icon="i-lucide-triangle-alert"
          :title="t('partialUsage')"
          :description="
            t('unavailableSessions') +
            ' · ' +
            report.skipped.toString() +
            ' / ' +
            t('partialSessions') +
            ' · ' +
            report.partial.toString()
          "
        />
        <AccountActivity
          v-if="view === 'limits'"
          :limits="report.limits"
          :data="null"
          :period="period"
        />
        <template v-else>
          <LocalActivity
            :sessions="report.sessions"
            :projects="projects"
            :period="period"
          />
          <p v-if="report.legacy" class="text-xs text-muted">
            {{ t("legacySessions") }} · {{ report.legacy }}
          </p>
        </template>
      </template>
    </div>
  </div>
</template>
