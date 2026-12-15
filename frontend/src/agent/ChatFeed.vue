<script setup lang="ts">
import { nextTick, onMounted, ref, useTemplateRef, watch } from "vue";
import { useResizeObserver } from "@vueuse/core";
import type { ScrollAreaVirtualizeOptions } from "@nuxt/ui";
import { t } from "../i18n";
import { attempt, historyCursor, loadingHistory, sync } from "./chat";
import { items } from "./transcript";
import type { Item } from "./types";
import AgentMessage from "./AgentMessage.vue";

type Feed = Parameters<NonNullable<ScrollAreaVirtualizeOptions["onChange"]>>[0];
const area = useTemplateRef<{ virtualizer: Feed; $el: HTMLElement }>("area");
const atEnd = ref(true);
const atTop = ref(true);
const unread = ref(false);
let lastOffset = 0;
const virtualize = {
  overscan: 5,
  estimateSize: 84,
  getItemKey: (index: number) => items[index]?.id ?? index,
  initialOffset: (list: Feed) => list.getTotalSize(),
  anchorTo: "end",
  followOnAppend: true,
  scrollEndThreshold: 64,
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

function latest(): void {
  area.value?.virtualizer.scrollToEnd();
}
async function earlier(): Promise<void> {
  if (historyCursor.value && !loadingHistory.value)
    await attempt(() => sync(true));
}
async function scroll(event: Event): Promise<void> {
  const node = event.target;
  if (!(node instanceof HTMLElement) || node.dataset.orientation !== "vertical")
    return;
  const offset = node.scrollTop;
  atEnd.value =
    node.scrollHeight - node.clientHeight - offset <=
    virtualize.scrollEndThreshold;
  atTop.value = offset < 100;
  if (atEnd.value) unread.value = false;
  const upward = offset < lastOffset;
  lastOffset = offset;
  if (atTop.value && upward && !atEnd.value) await earlier();
}
function readingPosition(): (() => void) | undefined {
  if (!area.value) return;
  if (atEnd.value) return latest;
  const { virtualizer, $el } = area.value;
  const top = $el.scrollTop;
  const row = virtualizer.getVirtualItemForOffset(top);
  if (!row) return;
  const inset = top - row.start;
  return () => {
    const index = items.findIndex((item) => item.id === row.key);
    if (index < 0) return;
    const position = virtualizer.getOffsetForIndex(index, "start");
    if (position) virtualizer.scrollToOffset(position[0] + inset);
  };
}
watch(
  () => items[0]?.id,
  async (first, previous) => {
    if (!first || !previous) return;
    const restore = readingPosition();
    if (restore) await nextTick(restore);
  },
);
useResizeObserver(
  () => area.value?.$el,
  () => {
    const restore = readingPosition();
    if (restore) requestAnimationFrame(restore);
  },
);
watch([() => items.at(-1)?.id, () => items.at(-1)?.text], () => {
  if (!atEnd.value) unread.value = true;
});
onMounted(async () => {
  await nextTick();
  latest();
});
</script>
<template>
  <div class="relative min-h-0 flex-1" @scroll.capture="scroll">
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
      @click="earlier"
      >{{ t("olderMessages") }}</UButton
    >
    <UButton
      v-if="!atEnd"
      class="absolute bottom-1 left-1/2 -translate-x-1/2 shadow-sm"
      :color="unread ? 'primary' : 'neutral'"
      variant="outline"
      size="xs"
      icon="i-lucide-arrow-down"
      @click="latest"
      >{{ t(unread ? "newMessages" : "latestMessages") }}</UButton
    >
  </div>
</template>
