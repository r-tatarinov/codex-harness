import { computed, ref, type Ref } from "vue";
import { request } from "../api";
import { prompt } from "./drafts";
import type { AgentInfo, Conversation } from "./types";

export function useModelSelection(
  info: Ref<AgentInfo | undefined>,
  conversation: Ref<Conversation | undefined>,
  target: Ref<string>,
  thread: Ref<string>,
): {
  model: Ref<string>;
  mode: Ref<string>;
  effort: Ref<string>;
  loadDefaults: () => Promise<void>;
  acceptSelection: (value: { model: string; effort: string }) => void;
  resetSelection: () => void;
} {
  const defaults = ref({ model: "", effort: "" });
  let defaultsReading = new AbortController();
  const selection = computed(
    () => prompt.value.selection ?? conversation.value ?? defaults.value,
  );
  const model = computed({
    get: () => selection.value.model,
    set: (value: string) => {
      const entry = info.value?.models.find((item) => item.model === value);
      prompt.value.selection = {
        model: value,
        effort: entry?.defaultReasoningEffort ?? "",
      };
    },
  });
  const mode = ref("default");
  const effort = computed({
    get: () => selection.value.effort,
    set: (value: string) => {
      prompt.value.selection = { model: model.value, effort: value };
    },
  });
  async function loadDefaults(): Promise<void> {
    defaultsReading.abort();
    defaultsReading = new AbortController();
    const { signal } = defaultsReading;
    const workspace = target.value;
    const result = await request("/agent/defaults", { workspace }, signal);
    if (!signal.aborted && workspace === target.value && !thread.value)
      defaults.value = result;
  }
  function acceptSelection(value: { model: string; effort: string }): void {
    defaults.value = value;
    if (conversation.value) Object.assign(conversation.value, value);
    delete prompt.value.selection;
  }

  function resetSelection(): void {
    defaultsReading.abort();
    defaults.value = { model: "", effort: "" };
  }
  return { model, mode, effort, loadDefaults, acceptSelection, resetSelection };
}
