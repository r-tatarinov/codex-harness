import { type Ref, ref, watch, onWatcherCleanup } from "vue";
import { promiseTimeout } from "@vueuse/core";
import { t } from "../i18n";
import { streamLines } from "../api";
import type { Meter } from "../usage/types";
import {
  attempt,
  info,
  initialize,
  conversation,
  issue,
  list,
  revision,
  sync,
  thread,
} from "./chat";
import type { Item } from "./types";

interface Notice {
  method: string;
  data: Partial<Item> & {
    itemId?: string;
    delta?: string;
    message?: string;
    error?: string;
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
async function listen(
  id: string,
  signal: AbortSignal,
  dispatch: (event: Notice) => void,
): Promise<void> {
  for await (const line of streamLines("/events", { thread: id }, signal)) {
    if (thread.value !== id || signal.aborted) return;
    if (line.startsWith("data: ")) dispatch(parse(line.slice(6)));
  }
}
function updateLimits(limits: Meter): void {
  const current = info.value;
  if (!current) return;
  const primary = current.limits?.limitId ?? "codex";
  if (limits.limitId && limits.limitId !== primary) return;
  info.value = {
    ...current,
    limits: { ...current.limits, ...limits },
  };
}

function applyState({ method, data }: Notice): boolean {
  if (method === "account/rateLimits/updated") {
    if (data.limits) updateLimits(data.limits);
    return true;
  }
  if (method !== "state" && method !== "hooks") return false;
  if (conversation.value) Object.assign(conversation.value, data);
  if (method === "hooks") revision.value++;
  return true;
}
export function useStream(): { live: Ref<Item[]>; online: Ref<boolean> } {
  const live = ref<Item[]>([]);
  const online = ref(false);
  function update({ data }: Notice): void {
    const id = data.id ?? data.itemId;
    if (!id) return;
    let item = live.value.find((i) => i.id === id);
    if (!item) {
      item = { id, type: data.type ?? "agentMessage" };
      live.value.push(item);
    }
    if (data.delta) item.text = (item.text ?? "") + data.delta;
    else Object.assign(item, data);
  }
  function dispatch(event: Notice): void {
    const { method, data } = event;
    if (method === "disconnected") {
      online.value = false;
      info.value = undefined;
      issue.value = t("disconnectedChat");
      return;
    }
    online.value = true;
    if (method === "account/updated") {
      info.value = undefined;
      initialize().catch((error: unknown) => {
        if (error instanceof Error) issue.value = error.message;
      });
      return;
    }
    if (applyState(event)) return;
    if (method === "turn/diff/updated") {
      revision.value++;
      return;
    }
    if (method.startsWith("item/")) {
      update(event);
      if (data.type === "fileChange") revision.value++;
      return;
    }
    const detail = data.error ?? data.message;
    if (detail) issue.value = detail;
    const id = thread.value;
    void sync()
      .then(async () => {
        if (thread.value !== id) return;
        if (!conversation.value?.active) live.value = [];
        if (["turn/started", "turn/completed", "sync"].includes(method))
          await list();
      })
      .catch((e: unknown) => {
        if (thread.value === id && e instanceof Error) issue.value = e.message;
      });
  }
  watch(
    thread,
    async (id) => {
      live.value = [];
      online.value = false;
      if (!id) return;
      const controller = new AbortController();
      const { signal } = controller;
      onWatcherCleanup(() => {
        controller.abort();
      });
      const cancelled = () => signal.aborted;
      while (!cancelled()) {
        await attempt(async () => {
          if (!info.value) await initialize();
          if (!cancelled()) await listen(id, signal, dispatch);
        });
        if (cancelled()) return;
        online.value = false;
        await promiseTimeout(3000);
      }
    },
    { immediate: true },
  );
  return { live, online };
}
