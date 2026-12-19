<script setup lang="ts">
import { computed, nextTick, onScopeDispose, ref, watch } from "vue";
import { watchDebounced } from "@vueuse/core";
import { t } from "../i18n";
import { attempt, prompt, thread, target, skillRevision } from "./chat";
import { usePromptHistory } from "./promptHistory";
import {
  commandOptions,
  filterSuggestions,
  promptToken,
  suggestions,
  type Suggestion,
  type Command,
} from "./promptOptions";
import PromptCommands from "./PromptCommands.vue";

const props = defineProps<{
  textarea: HTMLTextAreaElement | undefined;
  levels: string[];
}>();

const commands = ref<{
  run: (command: Command) => Promise<void>;
  busy: boolean;
}>();
const busy = computed(() => commands.value?.busy);
const token = ref<ReturnType<typeof promptToken>>();
const entries = ref<Suggestion[]>([]);
const current = ref(0);
let navigated = false;
const loading = ref(false);
const error = ref("");
const search = ref(false);
const queryText = ref("");
const options = computed(() => {
  const part = token.value;
  if (!part || part.kind === "@") return entries.value;
  const items = part.kind === "/" ? commandOptions() : entries.value;
  return filterSuggestions(items, part.query, loading.value);
});
const history = usePromptHistory(insert);
const groups = computed(() => [
  {
    id: "inputs",
    items: history.messages.value.map((text) => ({
      label: text,
      onSelect: () => {
        search.value = false;
        history.edit(text);
        insert(text);
      },
    })),
  },
]);
watchDebounced(
  queryText,
  async (term) => {
    const query = term.trim().toLowerCase();
    if (!query) return;
    for (let page = 0; page < 3 && history.more.value; page++) {
      if (term !== queryText.value || !search.value || history.loading.value)
        return;
      if (
        history.messages.value.some((message) =>
          message.toLowerCase().includes(query),
        )
      )
        return;
      await history.load();
    }
  },
  { debounce: 250 },
);
let timer: number | undefined;
let reading: AbortController | undefined;

function insert(text: string, caret = text.length): void {
  prompt.value.text = text;
  nextTick(() => {
    props.textarea?.focus();
    props.textarea?.setSelectionRange(caret, caret);
  }).catch(close);
}
function replace(value: string): void {
  const part = token.value;
  if (!part) return;
  const text = prompt.value.text;
  const prefix = text.slice(0, part.start) + value;
  const suffix = text.slice(part.end);
  const rest =
    value.endsWith(" ") && suffix.startsWith(" ") ? suffix.slice(1) : suffix;
  insert(prefix + rest, prefix.length);
  close();
}
function close(): void {
  window.clearTimeout(timer);
  reading?.abort();
  token.value = undefined;
  entries.value = [];
  loading.value = false;
  error.value = "";
}
watch(
  [prompt, thread, target, skillRevision, () => prompt.value.sending],
  () => {
    close();
    search.value = false;
  },
);
onScopeDispose(close);

function inspect(event?: Event): void {
  const input = props.textarea;
  if (!input || (event && event.target !== input)) return;
  if (event?.type === "input") history.edit(input.value);
  show(promptToken(input));
}
function show(part: ReturnType<typeof promptToken>): void {
  if (!part) {
    close();
    return;
  }
  current.value = 0;
  navigated = false;
  if (part.kind === "$" && token.value?.kind === "$") {
    token.value = part;
    return;
  }
  close();
  token.value = part;
  const { kind, query } = part;
  if (kind === "/") return;
  reading = new AbortController();
  const { signal } = reading;
  loading.value = true;
  async function load(source: Promise<Suggestion[]>): Promise<void> {
    try {
      const data = await source;
      if (signal.aborted) return;
      const selected = navigated && options.value[current.value];
      entries.value.push(...data);
      if (selected) current.value = options.value.indexOf(selected);
    } catch (reason) {
      if (!signal.aborted)
        error.value =
          reason instanceof Error ? reason.message : t("requestFailed");
    }
  }
  timer = window.setTimeout(
    () => {
      Promise.all(suggestions(kind, query, signal).map(load))
        .then(() => {
          if (!signal.aborted) loading.value = false;
        })
        .catch(close);
    },
    kind === "@" ? 160 : 0,
  );
}
function mention(): void {
  if (token.value) replace("@");
  else insert("@" + prompt.value.text, 1);
  nextTick(() => {
    inspect();
  }).catch(close);
}
function searchHistory(): void {
  close();
  queryText.value = "";
  search.value = true;
  if (!history.messages.value.length) history.load().catch(close);
}
function attach(item: Suggestion): boolean {
  const { skill, app } = item;
  const draft = prompt.value;
  if (skill && !draft.skills.some((entry) => entry.path === skill.path)) {
    if (draft.skills.length >= 8) return false;
    draft.skills.push({ ...skill, inline: true });
  }
  if (app && !draft.apps.some((entry) => entry.id === app.id)) {
    if (draft.apps.length >= 8) return false;
    draft.apps.push(app);
  }
  return true;
}
function choose(item: Suggestion): void {
  if (item.disabled) return;
  const command = item.command;
  if (command) {
    if (command === "mention") {
      mention();
      return;
    }
    replace("");
    attempt(async () => {
      await commands.value?.run(command);
    }).catch(close);
    return;
  }
  if (!attach(item)) {
    error.value = t("mentionLimit");
    return;
  }
  const path = token.value?.kind === "@";
  const label =
    path && /[\s"\\]/.test(item.label)
      ? JSON.stringify(item.label)
      : item.label;
  replace((path ? "@" : "") + label + " ");
}
function accept(): boolean {
  if (busy.value) return true;
  if (!token.value) return false;
  const item = options.value[current.value];
  if (item) choose(item);
  return !!item || loading.value || token.value.kind === "/";
}
function navigate(key: string): boolean {
  if (key === "Escape") {
    close();
    return true;
  }
  if (key === "Tab" || key === "Enter") return accept();
  const count = options.value.length;
  if (!["ArrowUp", "ArrowDown"].includes(key)) return false;
  if (count) {
    navigated = true;
    current.value =
      (current.value + (key === "ArrowUp" ? -1 : 1) + count) % count;
    document
      .getElementById(`prompt-option-${String(current.value)}`)
      ?.scrollIntoView({ block: "nearest" });
  }
  return true;
}
function keydown(event: KeyboardEvent): void {
  const input = props.textarea;
  if (
    !input ||
    event.target !== input ||
    event.isComposing ||
    event.shiftKey ||
    event.altKey ||
    event.metaKey
  )
    return;
  if (!handleKey(event, input)) return;
  event.preventDefault();
  event.stopPropagation();
}
function handleKey(event: KeyboardEvent, input: HTMLTextAreaElement): boolean {
  if (event.ctrlKey) {
    if (event.code !== "KeyR" || !thread.value) return false;
    searchHistory();
  } else if (token.value) {
    if (!navigate(event.key)) {
      if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key))
        close();
      return false;
    }
  } else return history.browse(event, input);
  return true;
}
defineExpose({
  inspect,
  keydown,
  close,
  accept,
  searchHistory,
  busy,
  option: computed(() =>
    options.value.length ? `prompt-option-${String(current.value)}` : undefined,
  ),
});
</script>
<template>
  <div
    v-if="token"
    class="absolute inset-x-0 bottom-full z-30 mb-2 overflow-hidden bg-default ring ring-default shadow-lg rounded-xl"
  >
    <div
      id="prompt-menu"
      role="listbox"
      :aria-label="t('suggestionsChat')"
      class="p-1 max-h-[min(36dvh,18rem)] overflow-y-auto overscroll-contain"
      @mousedown.prevent
    >
      <div
        v-for="(item, index) in options"
        :id="'prompt-option-' + index"
        :key="item.skill?.path ?? item.app?.id ?? item.label"
        role="option"
        :aria-selected="current === index"
        :title="item.disabled ? t('unavailableChat') : item.detail"
      >
        <UButton
          :disabled="!!item.disabled"
          :icon="item.icon"
          color="neutral"
          :variant="current === index ? 'soft' : 'ghost'"
          class="w-full text-left gap-2"
          type="button"
          @click="choose(item)"
        >
          <span
            class="truncate font-mono"
            :class="item.detail ? 'max-w-[52%] shrink-0' : ''"
            >{{ item.label }}</span
          >
          <span v-if="item.detail" class="text-muted truncate text-xs">{{
            item.detail
          }}</span>
          <UKbd
            v-if="current === index"
            class="hidden sm:inline-flex ms-auto"
            value="enter"
          />
        </UButton>
      </div>
      <p
        v-if="loading || error || !options.length"
        role="status"
        class="text-sm text-muted px-3 py-2"
      >
        {{ error || (loading ? t("loading") : t("noResults")) }}
      </p>
    </div>
  </div>
  <UProgress
    v-if="history.loading.value || busy"
    size="xs"
    class="absolute bottom-full"
    :aria-label="t('loading')"
  />
  <UModal v-model:open="search" :title="t('searchPrompts')">
    <template #body>
      <UCommandPalette
        v-model:search-term="queryText"
        :groups="groups"
        :virtualize="history.messages.value.length > 80"
        :placeholder="t('searchPrompts')"
        :loading="history.loading.value"
        class="max-h-[55dvh]"
      />
      <UButton
        v-if="history.more.value"
        variant="ghost"
        :loading="history.loading.value"
        @click="history.load"
        >{{ t("olderPrompts") }}</UButton
      >
    </template>
  </UModal>
  <PromptCommands
    ref="commands"
    :levels="levels"
    @history="searchHistory"
    @mention="mention"
  />
</template>
