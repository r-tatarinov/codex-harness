import { computed, ref, shallowRef, watch } from "vue";
import { request } from "../api";
import { state } from "../app";
import { t } from "../i18n";
import type { McpOverride } from "./mcpTypes";
import type { AccessMode } from "./permissionTypes";
import {
  clearTranscript,
  following,
  historyAhead,
  items,
  mergePage,
  overflow,
  unread,
  updateItem,
} from "./transcript";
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
  access?: AccessMode;
  selection?: { model: string; effort: string };
  mcp: McpOverride[];
  skills: { name: string; path: string }[];
  text: string;
  files: File[];
  sending: boolean;
  outgoing?: { id: string; text: string; accepted: boolean };
}
function emptyPrompt(): PromptDraft {
  return { text: "", files: [], skills: [], mcp: [], sending: false };
}
const drafts = new Map<string, PromptDraft>();
export const prompt = ref(emptyPrompt());
function hasInput(draft: PromptDraft): boolean {
  return (
    !!draft.text ||
    !!draft.files.length ||
    !!draft.skills.length ||
    !!draft.selection ||
    !!draft.mcp.length ||
    draft.access !== undefined ||
    !!draft.outgoing
  );
}
export const currentTitle = computed(
  () => threads.value.find((s) => s.id === thread.value)?.title,
);
export const active = computed(() => Boolean(conversation.value?.active));
export const pane = ref("");
export const revision = ref(0);
export const skillRevision = ref(0);
export const mcpRevision = ref(0);
export const refreshStream = ref(0);
const defaults = ref({ model: "", effort: "" });
let defaultsReading = new AbortController();
const selection = computed(
  () => prompt.value.selection ?? conversation.value ?? defaults.value,
);
export const model = computed({
  get: () => selection.value.model,
  set: (value: string) => {
    const entry = info.value?.models.find((item) => item.model === value);
    prompt.value.selection = {
      model: value,
      effort: entry?.defaultReasoningEffort ?? "",
    };
  },
});
export const mode = ref("default");
export const effort = computed({
  get: () => selection.value.effort,
  set: (value: string) => {
    prompt.value.selection = { model: model.value, effort: value };
  },
});
export async function loadDefaults(): Promise<void> {
  defaultsReading.abort();
  defaultsReading = new AbortController();
  const { signal } = defaultsReading;
  const workspace = target.value;
  const result = await request("/agent/defaults", { workspace }, signal);
  if (!signal.aborted && workspace === target.value && !thread.value)
    defaults.value = result;
}
export function acceptSelection(value: {
  model: string;
  effort: string;
}): void {
  defaults.value = value;
  if (conversation.value) Object.assign(conversation.value, value);
  delete prompt.value.selection;
}
export const historyCursor = ref<string | null>(null);
export const newerCursor = ref<string | null>(null);
export const loadingHistory = ref(false);
export interface AnswerDraft {
  fields: Map<string, { option?: string; text?: string }>;
  busy: boolean;
}
export const answerDrafts = new Map<string, AnswerDraft>();
let listing: AbortController | undefined;
let reading: AbortController | undefined;
watch(
  () => items.map((item) => item.clientId),
  (ids) => {
    const outgoing = prompt.value.outgoing;
    if (outgoing && ids.includes(outgoing.id)) delete prompt.value.outgoing;
  },
);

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

export function resetChat(workspace: string): void {
  listing?.abort();
  threads.value = [];
  cursor.value = null;
  search.value = "";
  archived.value = false;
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
    defaultsReading.abort();
    clearTranscript();
    historyCursor.value = null;
    newerCursor.value = null;
    following.value = true;
    historyAhead.value = false;
    unread.value = false;
    loadingHistory.value = false;
    conversation.value = undefined;
    defaults.value = { model: "", effort: "" };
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
export async function openWindow(workspace: string, id = ""): Promise<void> {
  await attempt(async () => {
    await request("/application/window", { workspace, thread: id });
  });
}
export async function sync(
  direction: "refresh" | "latest" | "older" | "newer" = "refresh",
  streaming: Item[] = [],
): Promise<void> {
  const id = thread.value;
  if (!id) return;
  reading?.abort();
  reading = new AbortController();
  const { signal } = reading;
  loadingHistory.value = true;
  try {
    let cursor = null;
    if (direction === "older") cursor = historyCursor.value;
    if (direction === "newer") cursor = newerCursor.value;
    const page = await request(
      "/threads/read",
      {
        thread: id,
        cursor,
        direction: direction === "newer" ? "asc" : "desc",
      },
      signal,
    );
    if (!signal.aborted) applyHistory(page, direction, streaming);
  } finally {
    if (!signal.aborted) loadingHistory.value = false;
  }
}
function applyHistory(
  page: AgentRoutes["/threads/read"],
  direction: "refresh" | "latest" | "older" | "newer",
  streaming: Item[],
): void {
  const { turns, workspace, ...snapshot } = page;
  if (workspace !== target.value) return;
  updateWindow(page, direction);
  if (direction === "older" || direction === "newer") return;
  for (const item of streaming) {
    if (item.turnId === snapshot.active) updateItem(item);
  }
  conversation.value = snapshot;
  const error = turns.at(-1)?.error;
  if (error) issue.value = error;
  revision.value++;
}
function updateWindow(
  page: AgentRoutes["/threads/read"],
  direction: "refresh" | "latest" | "older" | "newer",
): void {
  if (
    direction === "refresh" &&
    items.length &&
    (!following.value || historyAhead.value)
  )
    return;
  const newest = direction === "refresh" || direction === "latest";
  if (newest) clearTranscript();
  let older = page.cursor;
  let newer = page.backwards;
  if (newest) newer = null;
  if (direction === "newer") {
    older = page.backwards;
    newer = page.cursor;
  }
  const edges = mergePage(page.turns, older, newer, direction === "older");
  historyCursor.value = edges.older;
  newerCursor.value = edges.newer;
  historyAhead.value = !!edges.newer;
}
watch([overflow, following, loadingHistory], ([full, follow, loading]) => {
  if (full && follow && !loading && !historyAhead.value) refreshStream.value++;
});
export function addPrompt(value: string): void {
  prompt.value.text = [prompt.value.text, value].filter(Boolean).join("\n\n");
  if (window.innerWidth < 900) pane.value = "";
}
watch([target, thread, info], async () => {
  if (thread.value || !info.value) return;
  await attempt(loadDefaults);
});
export function bytes(size: number): string {
  const unit = Math.max(0, Math.min(4, Math.floor(Math.log2(size || 1) / 10)));
  return (
    (size / 1024 ** unit).toFixed(unit ? 1 : 0) +
    " " +
    (["B", "KiB", "MiB", "GiB", "TiB"][unit] ?? "")
  );
}
