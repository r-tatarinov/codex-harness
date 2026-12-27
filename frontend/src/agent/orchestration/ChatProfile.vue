<script setup lang="ts">
import { computed, onUnmounted, watch } from "vue";
import { request } from "../../api";
import { t } from "../../i18n";
import {
  active,
  issue,
  info,
  profileView,
  prompt,
  savingProfile,
  target,
  thread,
} from "../chat";
import { profileItems } from "./labels";

const options = computed(() => {
  const view = profileView.value;
  if (!view) return [];
  const inherited = view.profiles[view.inherited]?.name ?? t("nativeCodex");
  return [
    { value: "inherit", label: t("inheritProfile") + " · " + inherited },
    { value: "codex", label: t("nativeCodex") },
    ...profileItems(view.profiles),
  ];
});
const pinned = computed(
  () => profileView.value?.manual ?? prompt.value.selection,
);
let pending: AbortController | undefined;
function fetchProfile(signal: AbortSignal, choice?: string) {
  const workspace = target.value;
  const id = thread.value;
  const current = profileView.value;
  if (choice && current && id) {
    return request(
      "/orchestration/apply",
      { workspace, thread: id, choice, revision: current.revision },
      signal,
    );
  }
  const scope = id
    ? { workspace, thread: id }
    : { workspace, preview: choice ?? prompt.value.profile };
  return request("/orchestration/read", scope, signal);
}
async function update(choice?: string): Promise<void> {
  const draft = prompt.value;
  pending?.abort();
  pending = new AbortController();
  const { signal } = pending;
  savingProfile.value = true;
  try {
    const value = await fetchProfile(signal, choice);
    if (signal.aborted || draft !== prompt.value) return;
    profileView.value = value;
    if (choice) {
      if (!thread.value) draft.profile = choice;
      delete draft.selection;
    }
  } catch (error) {
    if (!signal.aborted)
      issue.value = error instanceof Error ? error.message : t("requestFailed");
  } finally {
    if (!signal.aborted) savingProfile.value = false;
  }
}
watch(
  [target, thread, info, active, () => prompt.value.sending],
  async () => {
    if (
      info.value &&
      target.value &&
      !prompt.value.sending &&
      (!active.value || !profileView.value)
    )
      await update();
  },
  { immediate: true },
);
onUnmounted(() => {
  pending?.abort();
  savingProfile.value = false;
});
</script>
<template>
  <USelect
    v-if="profileView"
    :model-value="profileView.choice"
    :items="options"
    icon="i-lucide-network"
    size="xs"
    variant="ghost"
    class="max-w-40"
    :aria-label="t('profileChoice')"
    :loading="savingProfile"
    :disabled="active || savingProfile || prompt.sending"
    @update:model-value="update"
    >{{
      profileView.profiles[profileView.selected]?.name ?? t("nativeCodex")
    }}</USelect
  >
  <UIcon
    v-else-if="savingProfile"
    name="i-lucide-loader-circle"
    class="animate-spin text-muted"
    :aria-label="t('loading')"
  />
  <UTooltip
    v-if="profileView && pinned && profileView.selected !== 'codex' && !active"
    :text="t('pinnedModel')"
  >
    <UButton
      size="xs"
      variant="soft"
      icon="i-lucide-rotate-ccw"
      :label="t('automaticModel')"
      :disabled="savingProfile || prompt.sending"
      @click="update(profileView.choice)"
    />
  </UTooltip>
</template>
