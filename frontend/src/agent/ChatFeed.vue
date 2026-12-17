<script setup lang="ts">
import {
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  useTemplateRef,
  watch,
} from "vue";
import {
  useDebounceFn,
  useDocumentVisibility,
  useEventListener,
  useResizeObserver,
} from "@vueuse/core";
import type { ScrollAreaVirtualizeOptions } from "@nuxt/ui";
import { t } from "../i18n";
import {
  attempt,
  historyCursor,
  newerCursor,
  loadingHistory,
  sync,
  issue,
  refreshStream,
} from "./chat";
import { following, historyAhead, items, overflow, unread } from "./transcript";
import type { Item } from "./types";
import AgentMessage from "./AgentMessage.vue";

type Feed = Parameters<NonNullable<ScrollAreaVirtualizeOptions["onChange"]>>[0];
const area = useTemplateRef<{ virtualizer: Feed; $el: HTMLElement }>("area");
const visible = useDocumentVisibility();
const atTop = ref(false);
let lastOffset = 0;
let manualUntil = 0;
let anchor: { id: string | number | bigint; inset: number } | undefined;
let frame: number | undefined;
const virtualize = {
  overscan: 5,
  estimateSize: 84,
  getItemKey: (index: number) => items[index]?.id ?? index,
  initialOffset: (list: Feed) => list.getTotalSize(),
  anchorTo: "end",
  followOnAppend: true,
  scrollEndThreshold: 64,
  onChange: (list: Feed) => {
    if (following.value && !historyAhead.value && !list.isAtEnd(1))
      scheduleRestore();
  },
} as const;
function message(item: Item) {
  const user = item.type === "userMessage";
  return {
    id: item.id,
    role: user ? "user" : "assistant",
    side: user ? "right" : "left",
    variant: user ? "soft" : "naked",
    parts: [],
  } as const;
}
function manual(): void {
  manualUntil = performance.now() + 1000;
}
function rememberPosition(): void {
  if (!area.value) return;
  const { virtualizer, $el } = area.value;
  const row = virtualizer.getVirtualItemForOffset($el.scrollTop);
  if (row) anchor = { id: row.key, inset: $el.scrollTop - row.start };
}
function restorePosition(): void {
  if (visible.value !== "visible" || !area.value) return;
  const { virtualizer } = area.value;
  if (following.value && !historyAhead.value) {
    virtualizer.scrollToEnd();
    return;
  }
  if (!anchor) return;
  const id = anchor.id;
  const index = items.findIndex((item) => item.id === id);
  if (index < 0) return;
  const position = virtualizer.getOffsetForIndex(index, "start");
  if (position) virtualizer.scrollToOffset(position[0] + anchor.inset);
}
function scheduleRestore(): void {
  if (frame !== undefined) cancelAnimationFrame(frame);
  frame = requestAnimationFrame(restorePosition);
}
async function latest(): Promise<void> {
  manualUntil = 0;
  following.value = true;
  if (historyAhead.value || overflow.value) {
    historyAhead.value = false;
    refreshStream.value++;
  }
  unread.value = false;
  await nextTick();
  scheduleRestore();
}
async function page(direction: "older" | "newer"): Promise<void> {
  const cursor =
    direction === "older" ? historyCursor.value : newerCursor.value;
  if (!cursor || loadingHistory.value) return;
  rememberPosition();
  await attempt(() => sync(direction));
  await nextTick();
  scheduleRestore();
}
async function scroll(event: Event): Promise<void> {
  const node = event.target;
  if (
    !(node instanceof HTMLElement) ||
    node.dataset.orientation !== "vertical" ||
    visible.value !== "visible" ||
    !node.clientHeight
  )
    return;
  atTop.value = node.scrollTop < 100;
  if (performance.now() > manualUntil) return;
  await trackReader(node);
}
async function trackReader(node: HTMLElement): Promise<void> {
  const offset = node.scrollTop;
  atTop.value = offset < 100;
  const end =
    node.scrollHeight - node.clientHeight - offset <=
    virtualize.scrollEndThreshold;
  const upward = offset < lastOffset;
  const downward = offset > lastOffset;
  lastOffset = offset;
  following.value = end && !historyAhead.value;
  if (following.value) unread.value = false;
  else rememberPosition();
  if (atTop.value && upward && !end) await page("older");
  else if (end && downward && historyAhead.value) await page("newer");
}
const resume = useDebounceFn(async () => {
  if (visible.value !== "visible") return;
  refreshStream.value++;
  await nextTick();
  area.value?.virtualizer.measure();
  scheduleRestore();
}, 100);
watch(visible, async (state) => {
  if (state === "visible") await resume();
});
useEventListener(window, ["focus", "pageshow"], () => {
  resume().catch((error: unknown) => {
    issue.value = error instanceof Error ? error.message : t("requestFailed");
  });
});
useResizeObserver(() => area.value?.$el, scheduleRestore);
watch(
  [
    () => items.at(-1)?.id,
    () => items.at(-1)?.text,
    () => items.at(-1)?.aggregatedOutput,
  ],
  () => {
    if (following.value) scheduleRestore();
    else unread.value = true;
  },
);
onMounted(async () => {
  await nextTick();
  scheduleRestore();
});
onBeforeUnmount(() => {
  if (frame !== undefined) cancelAnimationFrame(frame);
});
</script>
<template>
  <div
    class="relative min-h-0 flex-1"
    @scroll.capture="scroll"
    @wheel.passive="manual"
    @touchstart.passive="manual"
    @pointerdown="manual"
    @keydown="manual"
  >
    <UScrollArea
      ref="area"
      :items="items"
      :virtualize="virtualize"
      class="h-full [overflow-anchor:none] px-1"
      :ui="{ item: 'py-1.5 px-1' }"
      v-bind="{
        tabindex: 0,
        role: 'log',
        'aria-live': 'off',
        'aria-label': t('chat'),
      }"
    >
      <template #default="{ item }">
        <UChatMessage v-bind="message(item)" compact class="mx-auto max-w-3xl">
          <template #content><AgentMessage :item="item" /></template>
        </UChatMessage>
      </template>
    </UScrollArea>
    <UButton
      v-if="historyCursor && (atTop || loadingHistory || items.length === 0)"
      class="absolute top-1 left-1/2 -translate-x-1/2 shadow-sm"
      size="xs"
      color="neutral"
      variant="outline"
      icon="i-lucide-arrow-up"
      :loading="loadingHistory"
      @click="page('older')"
      >{{ t("olderMessages") }}</UButton
    >
    <div
      v-if="!following || historyAhead || unread"
      class="absolute bottom-1 left-1/2 -translate-x-1/2 flex gap-2"
    >
      <UButton
        v-if="newerCursor"
        :label="t('newerMessages')"
        :loading="loadingHistory"
        size="xs"
        color="neutral"
        variant="outline"
        @click="page('newer')"
      />
      <UButton
        :color="unread ? 'primary' : 'neutral'"
        variant="outline"
        size="xs"
        icon="i-lucide-arrow-down"
        @click="latest"
        >{{ t(unread ? "newMessages" : "latestMessages") }}</UButton
      >
    </div>
  </div>
</template>
