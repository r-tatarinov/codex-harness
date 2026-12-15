<script setup lang="ts">
import { ref, watchEffect } from "vue";
import { useColorMode } from "@vueuse/core";
import { FileDiff, File as CodeFile, parsePatchFiles } from "@pierre/diffs";
import type { Change, Finding } from "./types";
import { t } from "../i18n";
import { addPrompt } from "./chat";
const { change, source, findings, start } = defineProps<{
  change: Change;
  source: string;
  findings: Finding[];
  start: number;
}>();
const el = ref<HTMLDivElement>();
const mode = ref(start ? "source" : "unified");
const selected = ref(start || 1);
const comment = ref("");
const theme = useColorMode();
const error = ref("");
function annotation({ metadata }: { metadata: Finding }): HTMLElement {
  const tag = document.createElement("div");
  tag.textContent = metadata.code + " · " + metadata.message;
  tag.className = "bg-warning/10 text-warning px-3 py-1 text-xs";
  return tag;
}
function jump(step: number): void {
  const root = el.value?.firstElementChild?.shadowRoot;
  const lines = Array.from(
    root?.querySelectorAll<HTMLElement>("[data-line]") ?? [],
  );
  const hunks = lines
    .map((node) => Number(node.dataset.line))
    .filter((n, i, arr) => !i || n > (arr[i - 1] ?? 0) + 1);
  const next =
    step > 0
      ? hunks.find((n) => n > selected.value)
      : hunks.findLast((n) => n < selected.value);
  if (next && step) selected.value = next;
  root
    ?.querySelector('[data-line="' + selected.value.toString() + '"]')
    ?.scrollIntoView({ block: "center" });
}
watchEffect((cleanup) => {
  const node = el.value;
  if (!node) return;
  node.replaceChildren();
  error.value = "";
  const options = {
    themeType: theme.value === "dark" ? ("dark" as const) : ("light" as const),
    enableLineSelection: true,
    onLineSelectionEnd: (range: { start: number } | null) => {
      if (range) selected.value = range.start;
    },
    renderAnnotation: annotation,
  };
  const lineAnnotations = findings.map((f) => ({
    lineNumber: f.line,
    metadata: f,
    side: "additions" as const,
  }));
  const name = change.path;
  if (mode.value === "source") {
    const view = new CodeFile<Finding>(options);
    view.render({
      file: { name, contents: source },
      containerWrapper: node,
      lineAnnotations,
    });
    cleanup(() => {
      view.cleanUp();
    });
    if (start)
      requestAnimationFrame(() => {
        jump(0);
      });
    return;
  }
  const diff = new FileDiff<Finding>({
    ...options,
    diffStyle: mode.value === "split" ? "split" : "unified",
  });
  cleanup(() => {
    diff.cleanUp();
  });
  draw(diff, node, name, lineAnnotations);
});
function draw(
  diff: FileDiff<Finding>,
  node: HTMLElement,
  name: string,
  lineAnnotations: {
    side: "additions";
    lineNumber: number;
    metadata: Finding;
  }[],
): void {
  try {
    const patch = change.patch;
    if (["add", "delete"].includes(change.kind)) {
      diff.render({
        oldFile: { name, contents: change.kind === "delete" ? patch : "" },
        newFile: { name, contents: change.kind === "add" ? patch : "" },
        containerWrapper: node,
        lineAnnotations,
      });
      return;
    }
    const full = patch.startsWith("@@")
      ? "--- a/" + name + "\n+++ b/" + name + "\n" + patch
      : patch;
    const fileDiff = parsePatchFiles(full)[0]?.files[0];
    if (!fileDiff) {
      error.value = patch || t("emptyChange");
      return;
    }
    diff.render({ fileDiff, containerWrapper: node, lineAnnotations });
  } catch {
    error.value = change.patch || t("emptyChange");
  }
}
function send(): void {
  addPrompt(
    change.path + ":" + selected.value.toString() + "\n" + comment.value,
  );
  comment.value = "";
}
</script>
<template>
  <div class="flex flex-wrap gap-1 items-center">
    <UButton
      v-for="option in [
        { id: 'unified', name: t('unifiedChat') },
        { id: 'split', name: t('splitChat') },
        { id: 'source', name: t('fullChat') },
      ]"
      :key="option.id"
      color="neutral"
      size="xs"
      :variant="mode === option.id ? 'soft' : 'ghost'"
      @click="mode = option.id"
      >{{ option.name }}</UButton
    >
    <UButton
      variant="ghost"
      size="xs"
      icon="i-lucide-arrow-up"
      :aria-label="t('olderTurn')"
      @click="jump(-1)"
    />
    <UButton
      variant="ghost"
      size="xs"
      icon="i-lucide-arrow-down"
      :aria-label="t('nextTurn')"
      @click="jump(1)"
    />
  </div>
  <div ref="el" class="overflow-auto shrink-0 max-h-[50dvh] text-xs" />
  <pre v-if="error" class="text-xs whitespace-pre-wrap">{{ error }}</pre>
  <UTextarea
    v-model="comment"
    :placeholder="t('commentChat') + ' · ' + selected.toString()"
    class="w-full"
  />
  <UButton :disabled="!comment.trim()" variant="outline" @click="send">{{
    t("askChat")
  }}</UButton>
</template>
