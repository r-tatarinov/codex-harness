import { type Ref, ref, watch, onWatcherCleanup } from "vue";
import { promiseTimeout } from "@vueuse/core";
import { t } from "../i18n";
import { streamLines } from "../api";
import { panelStopped } from "../app";
import type { Meter } from "../usage/types";
import {
  attempt,
  info,
  initialize,
  conversation,
  issue,
  revision,
  sync,
  thread,
  refreshStream,
  skillRevision,
  mcpRevision,
} from "./chat";
import { appendDelta, updateItem } from "./transcript";
import type { Item } from "./types";

interface Notice {
  method: string;
  data: Partial<Item> & {
    items?: Item[];
    itemId?: string;
    delta?: string;
    message?: string;
    active?: string;
    limits?: Meter;
  };
}
function parse(line: string): Notice {
  const result: unknown = JSON.parse(line);
  if (
    !result ||
    typeof result !== "object" ||
    !("method" in result) ||
    typeof result.method !== "string" ||
    !("data" in result) ||
    !result.data ||
    typeof result.data !== "object"
  )
    throw new Error("Invalid Codex event");
  return { method: result.method, data: result.data };
}
function updateLimits(limits?: Meter): void {
  const current = info.value;
  if (!current || !limits) return;
  const primary = current.limits?.limitId ?? "codex";
  if (limits.limitId && limits.limitId !== primary) return;
  info.value = {
    ...current,
    limits: { ...current.limits, ...limits },
  };
}

function dispatch({ method, data }: Notice): void {
  if (method === "state") {
    if (conversation.value) Object.assign(conversation.value, data);
    if ("hooks" in data || data.active === "") revision.value++;
    return;
  }
  if (method === "turn/diff/updated") revision.value++;
  if (method === "item/started" || method === "item/completed")
    receiveItem(data);
  if (method === "error") issue.value = data.message ?? t("requestFailed");
}

function receiveItem(data: Partial<Item>): void {
  if (!data.id || !data.type || !data.turnId) return;
  updateItem({ ...data, id: data.id, type: data.type, turnId: data.turnId });
  if (data.type === "fileChange") revision.value++;
}

async function* notices(
  id: string,
  signal: AbortSignal,
): AsyncGenerator<Notice> {
  const deltas = new Map<string, string>();
  let timer: ReturnType<typeof setTimeout> | undefined;
  function flush(): void {
    clearTimeout(timer);
    timer = undefined;
    if (!signal.aborted && thread.value === id) {
      for (const [key, text] of deltas) appendDelta(key, text);
    }
    deltas.clear();
  }
  try {
    for await (const line of streamLines("/events", { thread: id }, signal)) {
      if (!line.startsWith("data: ")) continue;
      const event = parse(line.slice(6));
      const { itemId, delta } = event.data;
      if (itemId && delta) {
        deltas.set(itemId, (deltas.get(itemId) ?? "") + delta);
        timer ??= setTimeout(flush, 50);
      } else {
        if (event.method === "sync" || event.method === "item/completed")
          flush();
        yield event;
      }
    }
  } finally {
    flush();
  }
}

async function listen(
  id: string,
  signal: AbortSignal,
  online: Ref<boolean>,
): Promise<void> {
  for await (const event of notices(id, signal)) {
    if (signal.aborted || thread.value !== id) return;
    switch (event.method) {
      case "sync":
        await sync("refresh", event.data.items);
        online.value = thread.value === id;
        break;
      case "stopped":
        panelStopped();
        return;
      case "disconnected":
        issue.value = t("disconnectedChat");
        return;
      case "account/rateLimits/updated":
        updateLimits(event.data.limits);
        break;
      case "account/updated":
        await initialize();
        break;
      case "catalogs/changed":
        skillRevision.value++;
        mcpRevision.value++;
        break;
      default:
        dispatch(event);
    }
  }
}

export function useStream(): Ref<boolean> {
  const online = ref(false);
  watch(
    () => [thread.value, refreshStream.value] as const,
    async ([id]) => {
      online.value = false;
      if (!id) return;
      const controller = new AbortController();
      const { signal } = controller;
      onWatcherCleanup(() => {
        controller.abort();
      });
      const selected = () => !signal.aborted && thread.value === id;
      let refresh = !info.value;
      while (selected()) {
        if (refresh) await initialize();
        await attempt(() => listen(id, signal, online));
        if (!selected()) return;
        online.value = false;
        refresh = true;
        await promiseTimeout(3000);
      }
    },
    { immediate: true },
  );
  return online;
}
