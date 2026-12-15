import { computed, ref, shallowRef } from "vue";
import { request } from "../api";
import { state } from "../app";
import { t } from "../i18n";
import type { AgentInfo, Conversation, Thread } from "./types";

export const info = shallowRef<AgentInfo>();
export const thread = ref("");
export const target = ref("");
export const conversation = ref<Conversation>();
export const threads = ref<Thread[]>([]);
export const archived = ref(false);
export const search = ref("");
export const cursor = ref<string | null>(null);
export const issue = ref("");
export const prompt = ref("");
export const files = ref<File[]>([]);
export const currentTitle = computed(
  () => threads.value.find((s) => s.id === thread.value)?.title,
);
export const active = computed(() => Boolean(conversation.value?.active));
export const pane = ref("");
export const revision = ref(0);
let query = 0;
let reading = 0;

export function resetChat(workspace: string): void {
  query++;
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
  const id = ++query;
  const data = await request("/threads/list", {
    archived: archived.value,
    search: search.value,
    cursor: more ? cursor.value : null,
  });
  if (id !== query) return;
  threads.value = more ? [...threads.value, ...data.threads] : data.threads;
  cursor.value = data.cursor;
}
export function select(workspace: string, id = ""): void {
  if (!id || thread.value !== id || workspace !== target.value) {
    reading++;
    conversation.value = undefined;
    files.value = [];
    prompt.value = "";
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
    if (entry.id === thread.value && action !== "rename") select(target.value);
    await list();
  });
}
export async function sync(older = false): Promise<void> {
  const id = thread.value;
  if (!id) return;
  const current = ++reading;
  const previous = older ? conversation.value : undefined;
  const page = await request("/threads/read", {
    thread: id,
    cursor: previous?.cursor ?? null,
  });
  if (current !== reading || id !== thread.value) return;
  if (page.workspace !== target.value) return;
  if (previous) page.turns.push(...previous.turns);
  conversation.value = page;
  revision.value++;
}
export function addPrompt(value: string): void {
  prompt.value = [prompt.value, value].filter(Boolean).join("\n\n");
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
