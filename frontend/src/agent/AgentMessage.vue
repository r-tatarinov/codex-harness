<script setup lang="ts">
import { ref, watch, watchEffect, computed } from "vue";
import { marked } from "marked";
import DOMPurify from "dompurify";
import { t } from "../i18n";
import type { Item } from "./types";
import ChatQuestions from "./ChatQuestions.vue";
import { attempt, target, pane, thread, conversation } from "./chat";
import { request } from "../api";
const { item } = defineProps<{ item: Item }>();
const body = ref<HTMLDivElement>();
const open = ref(false);
const output = ref<{ text: string; more: boolean }>();
const page = ref(0);
const loading = ref(false);
const hasQuestions = computed(
  () => item.delivery === "async" && item.questions?.length,
);
async function readOutput(next: number): Promise<void> {
  loading.value = true;
  await attempt(async () => {
    output.value = await request("/threads/output", {
      thread: thread.value,
      turn: item.turnId,
      item: item.id,
      page: next,
    });
    page.value = next;
  });
  loading.value = false;
}
const text = computed(
  () =>
    item.aggregatedOutput ??
    item.text ??
    item.summary?.join("\n") ??
    item.changes?.map((c) => c.path).join("\n") ??
    "",
);
watch([open, () => item.deferred], async ([shown, deferred]) => {
  if (shown && deferred && !output.value && !loading.value) await readOutput(0);
});
watchEffect(() => {
  if (!body.value) return;
  const html = marked.parse(text.value, { async: false });
  body.value.replaceChildren(
    DOMPurify.sanitize(html, {
      RETURN_DOM_FRAGMENT: true,
      USE_PROFILES: { html: true },
      FORBID_TAGS: [
        "style",
        "img",
        "video",
        "audio",
        "form",
        "input",
        "button",
      ],
      FORBID_ATTR: ["style", "id", "name", "target"],
      ALLOWED_URI_REGEXP: /^https?:\/\//iu,
    }) ?? "",
  );
});
async function remember(): Promise<void> {
  const workspace = target.value;
  const current = thread.value;
  const note = text.value;
  if (!window.confirm(t("rememberChat") + "?")) return;
  const previous = await request("/memory/notes", { workspace });
  await request("/memory/notes", {
    workspace,
    text: [previous.text, note].filter(Boolean).join("\n\n"),
  });
  if (thread.value === current && workspace === target.value)
    pane.value = "memory";
}
async function copy(): Promise<void> {
  await navigator.clipboard.writeText(text.value);
}
</script>
<template>
  <div class="min-w-0 max-w-full wrap-anywhere">
    <div
      v-if="hasQuestions && conversation?.questions[item.id]"
      class="rounded-lg border border-accented p-3 sm:p-4"
    >
      <ChatQuestions :item="item.id" />
    </div>
    <template v-else-if="item.type === 'agentMessage' || item.type === 'plan'">
      <UBadge v-if="hasQuestions" variant="subtle" icon="i-lucide-check">{{
        t("answeredChat")
      }}</UBadge>
      <div ref="body" class="agent-markdown text-sm leading-6" />
      <UButton
        icon="i-lucide-copy"
        color="neutral"
        variant="ghost"
        size="xs"
        :aria-label="t('copyChat')"
        loading-auto
        @click="attempt(copy)"
      />
      <UButton
        icon="i-lucide-bookmark-plus"
        color="neutral"
        variant="ghost"
        size="xs"
        :aria-label="t('rememberChat')"
        loading-auto
        @click="attempt(remember)"
      />
    </template>
    <div v-else-if="item.type === 'userMessage'" class="whitespace-pre-wrap">
      {{ text }}
    </div>
    <details
      v-else-if="text || item.command || item.tool"
      class="text-xs text-muted"
      @toggle="open = $event.newState === 'open'"
    >
      <summary class="font-mono cursor-pointer">
        {{ item.command || item.tool || item.type }} · {{ item.status }}
      </summary>
      <template v-if="open">
        <UProgress v-if="loading" size="xs" :aria-label="t('loading')" />
        <pre
          :key="page"
          class="whitespace-pre-wrap overflow-auto max-h-80 mt-1"
          >{{ output?.text ?? text }}</pre>
        <div v-if="page || output?.more" class="mt-1 flex gap-1">
          <UButton
            size="xs"
            variant="ghost"
            :disabled="!page || loading"
            @click="readOutput(page - 1)"
            >{{ t("outputPrevious") }}</UButton
          >
          <UButton
            size="xs"
            variant="ghost"
            :disabled="output?.more === false"
            :loading="loading"
            @click="readOutput(page + 1)"
            >{{ t("outputNext") }}</UButton
          >
        </div>
      </template>
    </details>
  </div>
</template>
<style>
.agent-markdown :is(p, pre, ol, ul, table, blockquote) {
  margin-block: 0.65rem;
}
.agent-markdown :is(h1, h2, h3, h4) {
  font-weight: 600;
  margin-top: 1rem;
}
.agent-markdown pre {
  overflow: auto;
  background: var(--ui-bg-elevated);
  padding: 0.75rem;
  border-radius: var(--ui-radius);
}
.agent-markdown :is(ul, ol) {
  padding-left: 1.5rem;
  list-style: revert;
}
.agent-markdown table {
  display: block;
  overflow: auto;
}
.agent-markdown :is(th, td) {
  border: 1px solid var(--ui-border);
  padding: 0.3rem 0.6rem;
}
.agent-markdown a {
  color: var(--ui-primary);
  text-decoration: underline;
}
</style>
