<script setup lang="ts">
import { computed, watch } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import {
  active,
  attempt,
  beginThread,
  info,
  prompt,
  target,
  thread,
  mode,
  model,
  effort,
} from "./chat";
const models = computed(() => info.value?.models ?? []);
const selected = computed(() =>
  models.value.find((m) => m.model === model.value),
);
const levels = computed(
  () =>
    selected.value?.supportedReasoningEfforts.map((e) => e.reasoningEffort) ??
    [],
);
watch(
  models,
  (items) => {
    if (items.some((m) => m.model === model.value)) return;
    model.value =
      items.find((m) => m.isDefault)?.model ?? items[0]?.model ?? "";
  },
  { immediate: true },
);
watch(
  selected,
  (m) => {
    if (
      !m?.supportedReasoningEfforts.some(
        (level) => level.reasoningEffort === effort.value,
      )
    )
      effort.value = m?.defaultReasoningEffort ?? "";
  },
  { immediate: true },
);
async function attachment(file: File) {
  if (!file.type.startsWith("image/"))
    return { name: file.name, value: await file.text() };
  const value = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") resolve(reader.result);
      else reject(new Error(t("attachLimit")));
    };
    reader.onerror = () => {
      reject(new Error(t("attachLimit")));
    };
    reader.readAsDataURL(file);
  });
  return { name: file.name, value };
}
async function send(): Promise<void> {
  const draft = prompt.value;
  const { text, files } = draft;
  if (files.length > 8 || files.reduce((sum, f) => sum + f.size, 0) > 655360)
    throw new Error(t("attachLimit"));
  const workspace = target.value;
  const current = thread.value;
  const attachments = await Promise.all(files.map(attachment));
  if (draft !== prompt.value) return;
  const id = current || (await request("/threads/new", { workspace })).id;
  if (draft !== prompt.value) return;
  const message = text.trim() || t("fileComment");
  if (!current) beginThread(id, message);
  await request("/turns/start", {
    thread: id,
    text: message,
    mode: mode.value,
    model: model.value,
    effort: effort.value,
    files: attachments,
  });
  if (text === draft.text) draft.text = "";
  if (files === draft.files) draft.files = [];
}
async function submit(): Promise<void> {
  const draft = prompt.value;
  if (draft.sending || active.value) return;
  draft.sending = true;
  await attempt(send);
  draft.sending = false;
}
async function stop(): Promise<void> {
  await attempt(async () => {
    await request("/turns/stop", { thread: thread.value });
  });
}
</script>
<template>
  <UChatPrompt
    v-model="prompt.text"
    :files="prompt.files"
    :maxrows="6"
    :placeholder="t('placeholder')"
    :status="active ? 'streaming' : 'ready'"
    :disabled="!model || !info?.account || prompt.sending"
    accept="image/png,image/jpeg,image/webp,text/*,.ts,.vue,.py,.json,.md,.js"
    @update:files="prompt.files = $event ?? []"
    @submit="submit"
  >
    <template #footer="{ open }">
      <div class="flex flex-wrap gap-1 items-center flex-1 min-w-0">
        <UButton
          variant="ghost"
          color="neutral"
          icon="i-lucide-paperclip"
          :aria-label="t('addFiles')"
          @click="open()"
        />
        <USelect
          v-model="model"
          :items="models"
          value-key="model"
          label-key="displayName"
          size="xs"
          variant="ghost"
          class="max-w-40"
          :aria-label="t('modelChat')"
        />
        <USelect
          v-if="levels.length"
          v-model="effort"
          :items="levels"
          size="xs"
          variant="ghost"
          :aria-label="t('reasoning')"
        />
        <UButton
          v-if="info?.modes.includes('plan')"
          size="xs"
          :variant="mode === 'plan' ? 'soft' : 'ghost'"
          icon="i-lucide-list-checks"
          @click="mode = mode === 'plan' ? 'default' : 'plan'"
          >{{ t("planChat") }}</UButton
        >
      </div>
      <UChatPromptSubmit
        :status="active ? 'streaming' : 'ready'"
        :loading="prompt.sending"
        :disabled="
          !active &&
          (!info?.account ||
            !model ||
            (!prompt.files.length && !prompt.text.trim()))
        "
        :aria-label="t(active ? 'stopChat' : 'sendChat')"
        @stop="stop"
      />
    </template>
  </UChatPrompt>
</template>
