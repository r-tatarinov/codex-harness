import { computed, ref, shallowRef, watch } from "vue";
import { request } from "../api";
import { state } from "../app";
import { t } from "../i18n";
import { clearTranscript, mergePage, overlaps, updateItem } from "./transcript";
import type {
  AgentInfo,
  AgentRoutes,
  Conversation,
  Item,
  Thread,
} from "./types";

export const info = shallowRef<AgentInfo>();
export const thread = ref("");
export const target = ref("");
export const conversation = ref<Conversation>();
export const threads = ref<Thread[]>([]);
export const archived = ref(false);
export const search = ref("");
export const cursor = ref<string | null>(null);
export const issue = ref("");
interface PromptDraft {
  text: string;
  files: File[];
  sending: boolean;
}
function emptyPrompt(): PromptDraft {
  return { text: "", files: [], sending: false };
}
const drafts = new Map<string, PromptDraft>();
export const prompt = ref(emptyPrompt());
function hasInput(draft: PromptDraft): boolean {
  return !!draft.text || !!draft.files.length;
}
export const currentTitle = computed(
  () => threads.value.find((s) => s.id === thread.value)?.title,
);
export const active = computed(() => Boolean(conversation.value?.active));
export const pane = ref("");
export const revision = ref(0);
export const model = ref("");
export const mode = ref("default");
export const effort = ref("");
export const historyCursor = ref<string | null>(null);
export const loadingHistory = ref(false);
export interface AnswerDraft {
  fields: Map<string, { option?: string; text?: string }>;
  busy: boolean;
}
export const answerDrafts = new Map<string, AnswerDraft>();
let listing: AbortController | undefined;
let reading: AbortController | undefined;

watch(
  () => {
    const chat = conversation.value;
    return {
      busy: Boolean(chat?.active),
      waiting: Boolean(
        chat && (chat.approvals.length || Object.keys(chat.questions).length),
      ),
      entry: threads.value.find((entry) => entry.id === thread.value),
    };
  },
  ({ entry, busy, waiting }) => {
    if (!entry || !conversation.value) return;
    entry.active = busy;
    entry.waiting = waiting;
  },
);

export function confirmChatReset(): boolean {
  const unsent =
    hasInput(prompt.value) ||
    [...drafts.values()].some(hasInput) ||
    [...answerDrafts.values()].some((draft) => draft.fields.size);
  return !unsent || window.confirm(t("discardChatInput"));
}

export function resetChat(workspace: string): void {
  listing?.abort();
  answerDrafts.clear();
  threads.value = [];
  cursor.value = null;
  search.value = "";
  archived.value = false;
  drafts.clear();
  prompt.value = emptyPrompt();
  select(workspace);
}

export async function attempt(action: () => Promise<void>): Promise<void> {
  const workspace = target.value;
  const current = thread.value;
  issue.value = "";
  try {
    await action();
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") return;
    if (workspace === target.value && (!current || current === thread.value))
      issue.value = error instanceof Error ? error.message : t("requestFailed");
  }
}
export async function list(more = false): Promise<void> {
  listing?.abort();
  listing = new AbortController();
  const { signal } = listing;
  const data = await request(
    "/threads/list",
    {
      archived: archived.value,
      search: search.value,
      cursor: more ? cursor.value : null,
    },
    signal,
  );
  if (signal.aborted) return;
  const indexed = new Set(data.threads.map((entry) => entry.id));
  const unfiltered = !search.value && !archived.value;
  const retained = threads.value.filter(
    (entry) =>
      (more || (unfiltered && entry.provisional)) && !indexed.has(entry.id),
  );
  threads.value = [...retained, ...data.threads];
  cursor.value = data.cursor;
}
export function beginThread(id: string, title: string): void {
  thread.value = id;
  if (search.value || archived.value) return;
  threads.value.unshift({
    id,
    workspace: target.value,
    title: title.slice(0, 160),
    active: false,
    waiting: false,
    provisional: true,
  });
}
export function select(workspace: string, id = ""): void {
  if (!id || thread.value !== id || workspace !== target.value) {
    reading?.abort();
    clearTranscript();
    historyCursor.value = null;
    loadingHistory.value = false;
    conversation.value = undefined;
    const from = thread.value || `new:${target.value}`;
    const to = id || `new:${workspace}`;
    if (hasInput(prompt.value)) drafts.set(from, prompt.value);
    prompt.value = drafts.get(to) ?? emptyPrompt();
    drafts.delete(to);
    pane.value = "";
  }
  issue.value = "";
  target.value = workspace;
  thread.value = id;
}
export async function initialize(): Promise<void> {
  const workspace = state.project.id;
  await attempt(async () => {
    const result = await request("/agent/status");
    if (workspace !== state.project.id) return;
    info.value = result;
    await list();
  });
}
export async function manage(entry: Thread, action: string): Promise<void> {
  let title = "";
  if (action === "rename") {
    title = window.prompt(t("renameChat"), entry.title)?.trim() ?? "";
    if (!title) return;
  }
  if (action === "delete" && !window.confirm(t("deleteWarn"))) return;
  await attempt(async () => {
    await request("/threads/manage", {
      thread: entry.id,
      action,
      title,
      confirmed: action === "delete",
    });
    if (action !== "rename") {
      threads.value = threads.value.filter((row) => row.id !== entry.id);
      if (entry.id === thread.value) select(target.value);
      drafts.delete(entry.id);
    }
    await list();
  });
}
export async function sync(
  older = false,
  streaming: Item[] = [],
): Promise<void> {
  const id = thread.value;
  if (!id) return;
  reading?.abort();
  reading = new AbortController();
  const { signal } = reading;
  loadingHistory.value = true;
  try {
    const page = await request(
      "/threads/read",
      {
        thread: id,
        cursor: older ? historyCursor.value : null,
      },
      signal,
    );
    if (!signal.aborted && id === thread.value)
      applyHistory(page, older, streaming);
  } finally {
    if (!signal.aborted) loadingHistory.value = false;
  }
}
function applyHistory(
  page: AgentRoutes["/threads/read"],
  older: boolean,
  streaming: Item[],
): void {
  const { turns, cursor: previous, workspace, ...snapshot } = page;
  if (workspace !== target.value) return;
  if (older) historyCursor.value = previous;
  else if (!overlaps(turns)) {
    clearTranscript();
    historyCursor.value = previous;
  }
  mergePage(turns, older);
  if (older && conversation.value) {
    conversation.value.questions = {
      ...snapshot.questions,
      ...conversation.value.questions,
    };
    return;
  }
  for (const item of streaming) {
    if (item.turnId === snapshot.active) updateItem(item);
  }
  conversation.value = snapshot;
  const error = turns.at(-1)?.error;
  if (error) issue.value = error;
  revision.value++;
}
export function addPrompt(value: string): void {
  prompt.value.text = [prompt.value.text, value].filter(Boolean).join("\n\n");
  if (window.innerWidth < 900) pane.value = "";
}
export function bytes(size: number): string {
  const unit = Math.max(0, Math.min(4, Math.floor(Math.log2(size || 1) / 10)));
  return (
    (size / 1024 ** unit).toFixed(unit ? 1 : 0) +
    " " +
    (["B", "KiB", "MiB", "GiB", "TiB"][unit] ?? "")
  );
}
