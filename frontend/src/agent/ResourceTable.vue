<script setup lang="ts">
import { ref, computed } from "vue";
import { useRouter } from "vue-router";
import { useMetrics } from "./metrics";
import type { AgentPayloads, Metrics } from "./types";
import { t } from "../i18n";
import { bytes, select } from "./chat";
const { scope } = defineProps<{ scope: AgentPayloads["/resources"] }>();
const { metrics, failure } = useMetrics(scope, 2000);
type Process = Metrics["processes"][number];
const router = useRouter();
const search = ref("");
const order = ref<"name" | "cpu" | "rss" | "pid">("pid");
const selected = ref<Process>();
const rows = computed(() =>
  (metrics.value?.processes ?? [])
    .filter((p) =>
      [p.pid, p.name, p.thread]
        .join(" ")
        .toLowerCase()
        .includes(search.value.toLowerCase()),
    )
    .sort((a, b) => {
      const key = order.value;
      if (key === "name") return a.name.localeCompare(b.name);
      return key === "pid" ? a.pid - b.pid : b[key] - a[key];
    }),
);
const current = computed(() =>
  metrics.value?.processes.find(
    (p) =>
      p.pid === selected.value?.pid && p.started === selected.value.started,
  ),
);
const children = computed(
  () =>
    metrics.value?.processes.filter((p) => p.parent === current.value?.pid) ??
    [],
);
async function openThread(process: Process): Promise<void> {
  if (!process.workspace) return;
  select(process.workspace, process.thread);
  await router.push("/chat");
}
</script>
<template>
  <p class="text-sm text-muted">{{ t("resourceScope") }}</p>
  <UAlert v-if="failure" color="error" :title="failure" />
  <template v-if="metrics">
    <UBadge v-if="metrics.shared" color="neutral" variant="subtle">{{
      t("sharedServer")
    }}</UBadge>
    <dl
      class="grid grid-cols-2 lg:grid-cols-5 gap-4 bg-elevated/50 rounded-md p-4 text-sm"
    >
      <div>
        <dt>CPU</dt>
        <dd class="font-mono">
          {{ metrics.processes.length ? metrics.cpu.toFixed(1) + "%" : "—" }}
        </dd>
      </div>
      <div>
        <dt>RSS</dt>
        <dd class="font-mono">
          {{ metrics.processes.length ? bytes(metrics.rss) : "—" }}
        </dd>
      </div>
      <div>
        <dt>{{ t("peakChat") }}</dt>
        <dd class="font-mono">
          {{ metrics.peak ? bytes(metrics.peak) : "—" }}
        </dd>
      </div>
      <div>
        <dt>{{ t("sessionDisk") }}</dt>
        <dd class="font-mono">{{ bytes(metrics.sessions) }}</dd>
      </div>
      <div>
        <dt>{{ t("diskChat") }}</dt>
        <dd class="font-mono">
          {{ bytes(metrics.used) }} / {{ bytes(metrics.free) }}
        </dd>
      </div>
    </dl>
    <div class="flex flex-wrap gap-2 items-center">
      <h3 class="text-sm font-semibold me-auto">
        {{ t("processList") }} · {{ rows.length }}
      </h3>
      <UInput
        v-model="search"
        icon="i-lucide-search"
        :placeholder="t('search')"
        :aria-label="t('processList')"
      />
      <USelect
        v-model="order"
        :aria-label="t('sortChat')"
        :items="[
          { label: 'PID', value: 'pid' as const },
          { label: t('processName'), value: 'name' as const },
          { label: 'CPU', value: 'cpu' as const },
          { label: 'RSS', value: 'rss' as const },
        ]"
      />
    </div>
    <div class="max-h-80 overflow-y-auto text-sm">
      <div
        class="grid grid-cols-[4rem_1fr_4rem_5rem] sm:grid-cols-[5rem_1fr_6rem_7rem_1fr] gap-1 sticky top-0 bg-default py-2 px-1 border-b border-default font-medium"
      >
        <span>PID</span><span>{{ t("processName") }}</span
        ><span>CPU</span><span>RSS</span
        ><span class="max-sm:hidden">{{ t("sessionChat") }}</span>
      </div>
      <button
        v-for="row in rows"
        :key="row.pid"
        class="grid w-full items-center text-start grid-cols-[4rem_1fr_4rem_5rem] sm:grid-cols-[5rem_1fr_6rem_7rem_1fr] gap-1 text-xs sm:text-sm py-2 px-1 hover:bg-elevated cursor-pointer border-b border-default tabular-nums"
        @click="selected = row"
      >
        <span>{{ row.pid }}</span><span class="truncate text-primary">{{
          row.name
        }}</span>
        <span>{{ row.cpu.toFixed(1) }}%</span><span>{{ bytes(row.rss) }}</span
        ><span class="max-sm:hidden truncate">{{ row.thread }}</span>
      </button>
      <p v-if="!rows.length" class="py-4 text-muted">{{ t("noResults") }}</p>
    </div>
    <UModal
      :open="!!selected"
      :title="selected?.name ?? t('processName')"
      @update:open="selected = undefined"
    >
      <template #body>
        <dl v-if="current" class="grid grid-cols-2 gap-3 text-sm wrap-anywhere">
          <dt>PID</dt>
          <dd>{{ current.pid }}</dd>
          <dt>{{ t("parentPid") }}</dt>
          <dd>{{ current.parent }}</dd>
          <dt>{{ t("startedProcess") }}</dt>
          <dd>{{ new Date(current.started * 1000).toLocaleString() }}</dd>
          <dt>CPU</dt>
          <dd>{{ current.cpu.toFixed(1) }}%</dd>
          <dt>RSS</dt>
          <dd>{{ bytes(current.rss) }}</dd>
          <dt>{{ t("sessionChat") }}</dt>
          <dd>
            <UButton
              v-if="current.workspace"
              variant="link"
              class="p-0 break-all text-start"
              loading-auto
              @click="openThread(current)"
              >{{ current.thread }}</UButton><span v-else
              >{{ current.thread }} · {{ t("unknownChat") }}</span
            >
          </dd>
          <dt>{{ t("childrenPid") }}</dt>
          <dd>
            <UButton
              v-for="child in children"
              :key="child.pid"
              variant="link"
              @click="selected = child"
              >{{ child.name }} · {{ child.pid }}</UButton
            ><span v-if="!children.length">—</span>
          </dd>
        </dl>
        <p v-else>{{ t("processEnded") }}</p>
      </template></UModal
    >
  </template>
  <USkeleton v-else-if="!failure" class="h-48" />
</template>
