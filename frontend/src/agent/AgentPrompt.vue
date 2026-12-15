<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import { active, attempt, files, info, prompt, target, thread } from "./chat";
const mode = ref("default");
const model = ref("");
const effort = ref("");
const busy = ref(false);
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
    model.value =
      items.find((m) => m.isDefault)?.model ?? items[0]?.model ?? "";
  },
  { immediate: true },
);
watch(
  selected,
  (m) => {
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
  if (
    files.value.length > 8 ||
    files.value.reduce((sum, f) => sum + f.size, 0) > 655360
  )
    throw new Error(t("attachLimit"));
  const workspace = target.value;
  const current = thread.value;
  const text = prompt.value;
  const switched = () => workspace !== target.value || current !== thread.value;
  const attachments = await Promise.all(files.value.map(attachment));
  if (switched()) return;
  const id = current || (await request("/threads/new", { workspace })).id;
  if (switched()) return;
  thread.value = id;
  await request("/turns/start", {
    thread: id,
    text: text.trim() || t("fileComment"),
    mode: mode.value,
    model: model.value,
    effort: effort.value,
    files: attachments,
  });
  if (thread.value !== id) return;
  if (text === prompt.value) prompt.value = "";
  files.value = [];
}
async function submit(): Promise<void> {
  if (busy.value || active.value) return;
  busy.value = true;
  await attempt(send);
  busy.value = false;
}
async function stop(): Promise<void> {
  await attempt(async () => {
    await request("/turns/stop", { thread: thread.value });
  });
}
</script>
<template>
  <UChatPrompt
    v-model="prompt"
    :files="files"
    :maxrows="6"
    :placeholder="t('placeholder')"
    :status="active ? 'streaming' : 'ready'"
    :disabled="!model || !info?.account || busy"
    accept="image/png,image/jpeg,image/webp,text/*,.ts,.vue,.py,.json,.md,.js"
    @update:files="files = $event ?? []"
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
        :loading="busy"
        :disabled="
          !active &&
          (!info?.account || !model || (!files.length && !prompt.trim()))
        "
        :aria-label="t(active ? 'stopChat' : 'sendChat')"
        @stop="stop"
      />
    </template>
  </UChatPrompt>
</template>
