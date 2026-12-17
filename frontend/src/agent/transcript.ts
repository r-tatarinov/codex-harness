import { reactive, ref, shallowReactive } from "vue";
import type { Item, Turn } from "./types";

interface Page {
  ids: string[];
  older: string | null;
  newer: string | null;
}
export const items = shallowReactive<Item[]>([]);
export const following = ref(true);
export const historyAhead = ref(false);
export const unread = ref(false);
export const overflow = ref(false);
const index = new Map<string, Item>();
const pages: Page[] = [];
const TEXT_LIMIT = 16384;
const WINDOW_ITEMS = 200;
const WINDOW_BYTES = 2 * 1024 * 1024;

export function clearTranscript(): void {
  items.length = 0;
  index.clear();
  pages.length = 0;
  overflow.value = false;
}
function preview(item: Item): Item {
  const entry = { ...item, deferred: item.deferred ?? false };
  for (const key of ["text", "aggregatedOutput"] as const) {
    const value = entry[key];
    if (value && value.length > TEXT_LIMIT) {
      entry[key] = value.slice(0, TEXT_LIMIT);
      entry.deferred = true;
    }
  }
  return entry;
}
function remember(item: Item): Item {
  const entry = reactive(item);
  index.set(entry.id, entry);
  return entry;
}
function exceedsWindow(): boolean {
  return (
    items.length > WINDOW_ITEMS ||
    items.reduce((total, item) => total + textSize(item), 0) > WINDOW_BYTES
  );
}
function roomFor(item: Item, previous?: Item): boolean {
  const count = items.length + (previous ? 0 : 1);
  const size = items.reduce((total, entry) => total + textSize(entry), 0);
  return (
    count <= WINDOW_ITEMS &&
    size - textSize(previous) + textSize(item) <= WINDOW_BYTES
  );
}
function textSize(item?: Item): number {
  return (
    ((item?.text?.length ?? 0) + (item?.aggregatedOutput?.length ?? 0)) * 2
  );
}
export function mergePage(
  turns: Turn[],
  older: string | null,
  newer: string | null,
  prepend = false,
): { older: string | null; newer: string | null } {
  const batch = mergeTurns(turns);
  const page = { ids: batch.map((item) => item.id), older, newer };
  insertPage(page, batch, prepend);
  trimPages(prepend);
  return { older: pages[0]?.older ?? null, newer: pages.at(-1)?.newer ?? null };
}
function insertPage(page: Page, batch: Item[], prepend: boolean): void {
  const boundary = prepend ? pages[0] : pages.at(-1);
  if (!batch.length && boundary) {
    if (prepend) boundary.older = page.older;
    else boundary.newer = page.newer;
  } else if (prepend) {
    items.unshift(...batch);
    pages.unshift(page);
  } else {
    items.push(...batch);
    pages.push(page);
  }
}
function mergeTurns(turns: Turn[]): Item[] {
  const batch: Item[] = [];
  for (const turn of turns) {
    for (const item of turn.items) {
      const current = index.get(item.id);
      if (!current) batch.push(remember(preview(item)));
    }
  }
  return batch;
}
function trimPages(prepend: boolean): void {
  while (pages.length > 1 && exceedsWindow()) {
    const removed = prepend ? pages.pop() : pages.shift();
    if (!removed) break;
    const ids = new Set(removed.ids);
    for (const id of ids) index.delete(id);
    for (let position = items.length - 1; position >= 0; position--) {
      const item = items[position];
      if (item && ids.has(item.id)) items.splice(position, 1);
    }
  }
}
export function updateItem(item: Item): void {
  const current = index.get(item.id);
  if (!current && (!following.value || historyAhead.value || overflow.value)) {
    unread.value = true;
    return;
  }
  const entry = preview(item);
  if (!roomFor(entry, current)) {
    overflow.value = true;
    unread.value = true;
    return;
  }
  if (current) Object.assign(current, entry);
  else {
    items.push(remember(entry));
    let page = pages.at(-1);
    if (!page) {
      page = { ids: [], older: null, newer: null };
      pages.push(page);
    }
    page.ids.push(item.id);
  }
}
export function appendDelta(id: string, delta: string): void {
  const item = index.get(id);
  if (!item) {
    unread.value = true;
    return;
  }
  const key = item.type === "commandExecution" ? "aggregatedOutput" : "text";
  const value = (item[key] ?? "") + delta;
  const text = value.slice(0, TEXT_LIMIT);
  const entry = { ...item, [key]: text };
  if (!roomFor(entry, item)) {
    overflow.value = true;
    unread.value = true;
    return;
  }
  item[key] = text;
  if (value.length > TEXT_LIMIT) item.deferred = true;
  if (!following.value) unread.value = true;
}
