import { reactive, shallowReactive } from "vue";
import type { Item, Turn } from "./types";

export const items = shallowReactive<Item[]>([]);
const index = new Map<string, Item>();

export function clearTranscript(): void {
  items.length = 0;
  index.clear();
}

function remember(item: Item): Item {
  const entry = reactive(item);
  index.set(entry.id, entry);
  return entry;
}

export function overlaps(turns: Turn[]): boolean {
  return turns.some((turn) => turn.items.some((item) => index.has(item.id)));
}

export function mergePage(turns: Turn[], older: boolean): void {
  const batch: Item[] = [];
  for (const turn of turns) {
    for (const item of turn.items) {
      const current = index.get(item.id);
      if (!current) batch.push(remember(item));
      else if (!older) Object.assign(current, item);
    }
  }
  if (older) items.unshift(...batch);
  else items.push(...batch);
}

export function updateItem(item: Item): void {
  const current = index.get(item.id);
  if (current) Object.assign(current, item);
  else items.push(remember(item));
}

export function appendDelta(id: string, delta: string): void {
  const item = index.get(id);
  if (!item) return;
  const key = item.type === "commandExecution" ? "aggregatedOutput" : "text";
  item[key] = (item[key] ?? "") + delta;
}
