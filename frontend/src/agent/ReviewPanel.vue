<script setup lang="ts">
import { ref, computed, watch, onBeforeUnmount } from "vue";
import { watchDebounced } from "@vueuse/core";
import { items } from "./transcript";
import { request } from "../api";
import {
  thread,
  active,
  conversation,
  pane,
  attempt,
  addPrompt,
  revision,
} from "./chat";
import type { Change, Finding, Report } from "./types";
import CodeReview from "./CodeReview.vue";
import { t } from "../i18n";
const mode = ref("turn");
const files = ref<Change[]>([]);
const cursor = ref<string | null>(null);
const chosen = ref<Change>();
const source = ref("");
const line = ref(0);
const report = ref<Report>();
const session = thread.value;
let loading: AbortController | undefined;
let opening: AbortController | undefined;
onBeforeUnmount(() => {
  loading?.abort();
  opening?.abort();
});
const id = computed(() =>
  active.value ? conversation.value?.active : items.at(-1)?.turnId,
);
const findings = computed(
  () =>
    report.value?.items.filter((row) => row.path === chosen.value?.path) ?? [],
);
function count(change: Change): string {
  const lines = change.patch.split("\n");
  if (change.kind === "add" || change.kind === "delete")
    return (
      (change.kind === "add" ? "+" : "−") +
      (lines.length - Number(change.patch.endsWith("\n"))).toString()
    );
  return (
    "+" +
    lines
      .filter((l) => l.startsWith("+") && !l.startsWith("+++"))
      .length.toString() +
    " −" +
    lines
      .filter((l) => l.startsWith("-") && !l.startsWith("---"))
      .length.toString()
  );
}
async function load(more = false): Promise<void> {
  loading?.abort();
  loading = new AbortController();
  const { signal } = loading;
  const turn = id.value;
  if (turn && !more) {
    const data = await request(
      "/quality/report",
      { thread: session, turn },
      signal,
    );
    if (signal.aborted) return;
    report.value = data;
  }
  if (pane.value === "quality") return;
  await loadChanges(more, signal);
}
async function loadChanges(more: boolean, signal: AbortSignal): Promise<void> {
  const page = await request(
    "/changes/list",
    {
      thread: session,
      mode: mode.value,
      turn: id.value ?? null,
      cursor: more ? cursor.value : null,
    },
    signal,
  );
  if (signal.aborted) return;
  files.value = more ? [...files.value, ...page.files] : page.files;
  cursor.value = page.cursor;
}
async function open(change: Change, start = 0): Promise<void> {
  opening?.abort();
  opening = new AbortController();
  const { signal } = opening;
  const preview = await request(
    "/changes/file",
    {
      thread: session,
      path: change.path,
      tree: mode.value === "tree" && !start,
    },
    signal,
  );
  if (signal.aborted) return;
  if (preview.patch !== undefined) change.patch = preview.patch;
  chosen.value = change;
  source.value = preview.content;
  line.value = start;
}
function finding(row: Finding): string {
  return (
    [row.path, row.line, row.column].join(":") +
    " " +
    row.code +
    " " +
    row.message
  );
}
async function inspect(row: Finding): Promise<void> {
  await attempt(() =>
    open(
      { path: row.path, patch: "", turn: "", kind: "update", old: null },
      row.line,
    ),
  );
}
watchDebounced(revision, () => attempt(() => load()), {
  debounce: 450,
  maxWait: 2000,
});
watch(
  [mode, pane, id],
  async () => {
    opening?.abort();
    chosen.value = undefined;
    report.value = undefined;
    files.value = [];
    cursor.value = null;
    await attempt(() => load());
  },
  { immediate: true },
);
</script>
<template>
  <div v-if="pane === 'changes'" class="space-y-2">
    <div class="flex gap-2">
      <USelect
        v-model="mode"
        class="grow"
        :items="[
          { label: t('lastChat'), value: 'turn' },
          { label: t('sessionChat'), value: 'session' },
          { label: t('treeChat'), value: 'tree' },
        ]"
      /><UButton
        icon="i-lucide-refresh-cw"
        variant="ghost"
        :aria-label="t('refresh')"
        loading-auto
        @click="attempt(() => load())"
      />
    </div>
    <p class="text-xs text-muted">
      {{ t(mode === "tree" ? "treeWarning" : "turnWarning") }}
    </p>
    <p v-if="!files.length" class="text-sm">{{ t("emptyChange") }}</p>
    <div class="max-h-52 overflow-auto">
      <button
        v-for="(change, index) in files"
        :key="index"
        class="flex w-full p-1 gap-2 text-start font-mono text-xs hover:bg-elevated rounded"
        :title="change.turn"
        @click="attempt(() => open(change))"
      >
        <UBadge color="neutral" variant="subtle">{{ change.kind }}</UBadge><span
          class="flex-1 wrap-anywhere"
          >{{ change.old ? change.old + " → " : "" }}{{ change.path }}</span
        ><span v-if="change.patch || change.count" class="text-primary">{{
          change.count ?? count(change)
        }}</span>
      </button>
    </div>
    <UButton
      v-if="cursor"
      variant="ghost"
      loading-auto
      @click="attempt(() => load(true))"
      >{{ t("older") }}</UButton
    >
  </div>
  <template v-else>
    <details
      v-for="hook in conversation?.hooks"
      :key="hook.id"
      class="text-xs wrap-anywhere"
    >
      <summary class="cursor-pointer font-mono">
        {{ hook.eventName }} · {{ hook.status }} {{ hook.durationMs }}ms
      </summary>
      <pre class="whitespace-pre-wrap"
        >{{ hook.statusMessage }} {{
          hook.entries.map((e) => e.text).join("\n")
        }}</pre>
    </details>
    <p v-if="!report?.source">{{ t("noTurnReport") }}</p>
    <template v-else>
      <p class="text-xs text-muted">
        {{ report.source }} · {{ report.status }} {{ report.analyzer }} ·
        {{ report.items.length }} /
        {{ report.total }}
      </p>
      <div class="max-h-64 shrink-0 overflow-auto divide-y divide-default">
        <div
          v-for="(row, index) in report.items"
          :key="index"
          class="py-2 text-xs"
        >
          <UBadge :color="row.new ? 'error' : 'neutral'"
            >{{ row.tool }} · {{ t(row.new ? "newDebt" : "debtChat") }}</UBadge
          >
          <UButton
            size="xs"
            variant="ghost"
            icon="i-lucide-message-square-plus"
            :aria-label="t('askChat')"
            @click="addPrompt(finding(row))"
          />
          <button
            class="block text-start font-mono wrap-anywhere hover:underline"
            @click="inspect(row)"
          >
            {{ finding(row) }}
          </button>
        </div>
      </div>
    </template>
  </template>
  <CodeReview
    v-if="chosen"
    :key="chosen.turn + chosen.path + line.toString()"
    :change="chosen"
    :findings="findings"
    :source="source"
    :start="line"
  />
</template>
