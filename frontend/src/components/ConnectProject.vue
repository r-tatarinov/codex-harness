<script setup lang="ts">
import { computed, nextTick, ref, shallowRef, useTemplateRef } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import { launchCommand } from "../pwa";
import { files, prompt } from "../agent/chat";

defineProps<{ chat: boolean }>();
const emit = defineEmits<{ close: []; connected: [id: string] }>();
const path = ref("");
const folderInput = useTemplateRef<{ inputRef: HTMLInputElement }>(
  "folderInput",
);
const busy = ref<"choose" | "connect">();
const failure = shallowRef<Error>();
const remote = computed(() => failure.value?.cause === 403);
const error = computed(() => {
  if (remote.value) return t("localBrowser");
  if (failure.value?.cause === 422) return t("folderAccess");
  return failure.value?.message ?? false;
});

function focusFolder(): void {
  const input = folderInput.value?.inputRef;
  if (!input) return;
  input.focus();
  input.scrollLeft = input.scrollWidth;
}

async function connect(): Promise<void> {
  if (!path.value.trim()) return;
  if (
    (prompt.value || files.value.length) &&
    !window.confirm(t("discardChatInput"))
  )
    return;
  const project = await request("/projects/connect", {
    path: path.value,
    confirmed: true,
  });
  emit("connected", project.id);
}

async function submit(action: "choose" | "connect"): Promise<void> {
  if (busy.value) return;
  busy.value = action;
  failure.value = undefined;
  try {
    if (action === "choose") {
      const selected = await request("/projects/pick-directory", {});
      if (selected.path) path.value = selected.path;
      return;
    }
    await connect();
  } catch (reason) {
    const problem =
      reason instanceof Error ? reason : new Error(t("requestFailed"));
    failure.value =
      action === "choose" && problem.cause === 400
        ? new Error(t("folderDialogUnavailable"))
        : problem;
  } finally {
    busy.value = undefined;
    if (action === "choose") await nextTick(focusFolder);
  }
}
</script>

<template>
  <UModal
    :open="true"
    :title="t('addProject')"
    :description="t('addHint')"
    :dismissible="!busy"
    :close="!busy"
    @update:open="emit('close')"
  >
    <template #body>
      <form
        spellcheck="false"
        class="space-y-4"
        @submit.prevent="submit('connect')"
      >
        <UFormField
          :label="t('projectFolder')"
          name="directory"
          :error="error"
          :ui="{ labelWrapper: 'flex-wrap' }"
        >
          <template #hint>
            <UButton
              type="button"
              size="xs"
              icon="i-lucide-folder-open"
              variant="soft"
              :disabled="!!busy"
              :loading="busy === 'choose'"
              @click="submit('choose')"
              >{{ t("chooseFolder") }}</UButton
            >
          </template>
          <UInput
            ref="folderInput"
            v-model="path"
            icon="i-lucide-folder"
            autofocus
            :disabled="!!busy"
            required
            autocomplete="off"
            placeholder="~/projects/example"
            class="w-full"
            :ui="{ base: 'font-mono' }"
            @update:model-value="failure = undefined"
          />
        </UFormField>
        <code
          v-if="remote"
          class="block rounded bg-elevated p-3 text-sm wrap-anywhere"
          >{{ launchCommand }} --cwd /path/to/project</code
        >
        <div class="flex justify-end gap-2">
          <UButton
            type="button"
            color="neutral"
            variant="outline"
            :disabled="!!busy"
            @click="emit('close')"
            >{{ t("cancel") }}</UButton
          >
          <UButton
            type="submit"
            :loading="busy === 'connect'"
            :disabled="!!busy || !path.trim()"
            >{{ t(chat ? "openProjectChat" : "addProject") }}</UButton
          >
        </div>
      </form>
    </template>
  </UModal>
</template>
