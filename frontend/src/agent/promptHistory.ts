import { type Ref, onScopeDispose, ref, watch } from "vue";
import { request } from "../api";
import { attempt, prompt, thread } from "./chat";
import { syncMentions } from "./drafts";

function useInputPages(resetNavigation: () => void) {
  const messages = ref<string[]>([]);
  const more = ref(true);
  const loading = ref(false);
  let cursor: string | null = null;
  let reading: AbortController | undefined;

  function reset(): void {
    reading?.abort();
    loading.value = false;
    messages.value = [];
    more.value = true;
    resetNavigation();
    cursor = null;
  }
  watch([prompt, thread, () => prompt.value.sending], reset);
  onScopeDispose(reset);

  async function load(): Promise<void> {
    if (!thread.value || loading.value || !more.value) return;
    reading = new AbortController();
    const { signal } = reading;
    loading.value = true;
    await attempt(async () => {
      do {
        const page = await request(
          "/threads/inputs",
          { thread: thread.value, cursor },
          signal,
        );
        if (signal.aborted) return;
        more.value = !!page.cursor && page.cursor !== cursor;
        cursor = page.cursor;
        messages.value.push(...page.messages);
        if (page.messages.length) break;
      } while (more.value);
    });
    if (!signal.aborted) loading.value = false;
  }

  return { messages, more, loading, load };
}

export function usePromptHistory(insert: (text: string) => void): {
  messages: Ref<string[]>;
  more: Ref<boolean>;
  loading: Ref<boolean>;
  load: () => Promise<void>;
  browse: (event: KeyboardEvent, input: HTMLTextAreaElement) => boolean;
  edit: (text: string) => void;
} {
  let index = -1;
  let original:
    Pick<typeof prompt.value, "text" | "skills" | "apps" | "files"> | undefined;
  let revision = 0;
  const pages = useInputPages(reset);
  const { messages, loading, load } = pages;

  function reset(): void {
    index = -1;
    revision++;
    original = undefined;
  }

  async function navigate(step: number): Promise<void> {
    const next = index + step;
    const draft = prompt.value;
    const { text, files, skills, apps } = draft;
    const current = revision;
    if (next >= messages.value.length) await load();
    if (
      revision !== current ||
      draft !== prompt.value ||
      draft.text !== text ||
      draft.sending
    )
      return;
    if (next === -1 && original) {
      Object.assign(draft, original);
      original = undefined;
    } else {
      const value = messages.value[next];
      if (value === undefined) return;
      if (index === -1) original = { text, files, skills, apps };
      draft.files = [];
      draft.skills = [];
      draft.apps = [];
      draft.text = value;
    }
    index = next;
    insert(draft.text);
  }

  function boundary(input: HTMLTextAreaElement, up: boolean): boolean {
    if (input.selectionStart !== input.selectionEnd) return false;
    const after = input.value.slice(input.selectionEnd);
    if (!up) return index >= 0 && !after.includes("\n");
    if (index >= 0 && !after) return true;
    return !input.value.slice(0, input.selectionStart).includes("\n");
  }
  function browse(event: KeyboardEvent, input: HTMLTextAreaElement): boolean {
    if (!thread.value || !["ArrowUp", "ArrowDown"].includes(event.key))
      return false;
    const up = event.key === "ArrowUp";
    if (!boundary(input, up)) return false;
    if (!loading.value) navigate(up ? 1 : -1).catch(reset);
    return true;
  }
  function edit(text: string): void {
    reset();
    syncMentions(text);
  }
  return { ...pages, browse, edit };
}
