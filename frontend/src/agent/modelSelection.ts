import { computed, ref, type Ref } from "vue";
import { request } from "../api";
import { prompt } from "./drafts";
import type { ModelChoice, ProfileView } from "./orchestration/types";
import type { AgentInfo, AgentRoutes, Conversation } from "./types";

interface ModelSelection {
  model: Ref<string>;
  mode: Ref<string>;
  effort: Ref<string>;
  defaults: Ref<AgentRoutes["/agent/defaults"]>;
  loadDefaults: () => Promise<void>;
  acceptSelection: (value: ModelChoice) => void;
  resetSelection: () => void;
}

const empty = { model: "", effort: "", serviceTier: null, fastEnabled: false };

export function useModelSelection(
  info: Ref<AgentInfo | undefined>,
  conversation: Ref<Conversation | undefined>,
  target: Ref<string>,
  thread: Ref<string>,
  profile: Ref<ProfileView | undefined>,
): ModelSelection {
  const defaults = ref<AgentRoutes["/agent/defaults"]>(empty);
  let defaultsReading = new AbortController();
  const mode = ref("default");
  const selection = computed(() => {
    const chat = conversation.value;
    if (chat?.active) return chat;
    return (
      prompt.value.selection ??
      profile.value?.suggested[mode.value] ??
      chat ??
      defaults.value
    );
  });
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
    if (signal.aborted || workspace !== target.value) return;
    const { model, effort } = thread.value ? defaults.value : result;
    defaults.value = { ...result, model, effort };
  }
  function acceptSelection({ model, effort }: ModelChoice): void {
    defaults.value = { ...defaults.value, model, effort };
    if (conversation.value && !conversation.value.active)
      Object.assign(conversation.value, { model, effort });
    delete prompt.value.selection;
  }

  function resetSelection(): void {
    defaultsReading.abort();
    profile.value = undefined;
    mode.value = "default";
    defaults.value = empty;
  }
  return {
    model,
    mode,
    effort,
    defaults,
    loadDefaults,
    acceptSelection,
    resetSelection,
  };
}
