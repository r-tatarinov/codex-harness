<script setup lang="ts">
import { computed, ref } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import {
  active,
  attempt,
  beginThread,
  info,
  prompt,
  pane,
  target,
  thread,
  mode,
  model,
  effort,
  conversation,
  refreshStream,
  acceptSelection,
} from "./chat";
import { following, historyAhead } from "./transcript";
import type { AgentPayloads } from "./types";
import type { SkillChoice } from "./skillTypes";
import PromptMenu from "./PromptMenu.vue";
import { removeApp, removeSkill, syncMentions } from "./drafts";
const menu = ref<InstanceType<typeof PromptMenu>>();
const composer = ref<{ textareaRef?: HTMLTextAreaElement }>();
const models = computed(() => info.value?.models ?? []);
const selected = computed(() =>
  models.value.find((m) => m.model === model.value),
);
const levels = computed(
  () =>
    selected.value?.supportedReasoningEfforts.map((e) => e.reasoningEffort) ??
    [],
);
function onBlur(event: FocusEvent): void {
  if (
    event.currentTarget instanceof Node &&
    event.relatedTarget instanceof Node &&
    event.currentTarget.contains(event.relatedTarget)
  )
    return;
  menu.value?.close();
}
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
  syncMentions(text);
  const skills = draft.skills;
  const apps = draft.apps;
  const workspace = target.value;
  const current = thread.value;
  const turn = conversation.value?.active;
  const choice = { model: model.value, effort: effort.value };
  const attachments = await prepareFiles(files);
  if (draft !== prompt.value) return;
  const id =
    current ||
    (
      await request("/threads/new", {
        workspace,
        mcp: draft.mcp,
        access: draft.access ?? null,
        confirmed: draft.access !== undefined,
      })
    ).id;
  if (draft !== prompt.value) return;
  const message = text.trim() || t("fileComment");
  if (!current) {
    beginThread(id, message);
    delete draft.access;
    draft.mcp = [];
  }
  const content = {
    thread: id,
    text: message,
    files: attachments,
    client_id: draft.outgoing?.id ?? null,
    skills: skills.map((skill) => skill.path),
    apps: apps.map((app) => app.id),
  };
  await deliver(content, turn, choice);
  finishDelivery(draft, id, { text, files, skills, choice });
}
function finishDelivery(
  draft: typeof prompt.value,
  id: string,
  sent: {
    text: string;
    files: File[];
    skills: SkillChoice[];
    choice: { model: string; effort: string };
  },
): void {
  const { text, files, skills, choice } = sent;
  if (draft.outgoing) draft.outgoing.accepted = true;
  if (thread.value === id) {
    acceptSelection(choice);
    following.value = true;
    historyAhead.value = false;
    refreshStream.value++;
  }
  if (text === draft.text) {
    draft.text = "";
    draft.apps = [];
  }
  if (files === draft.files) draft.files = [];
  draft.skills = draft.skills.filter(
    (skill) => !skills.some((sent) => sent.path === skill.path),
  );
}
async function deliver(
  content: Omit<AgentPayloads["/turns/steer"], "turn">,
  turn: string | undefined,
  choice: { model: string; effort: string },
): Promise<void> {
  if (turn) await request("/turns/steer", { ...content, turn });
  else
    await request("/turns/start", {
      ...content,
      mode: mode.value,
      ...choice,
    });
}
async function prepareFiles(files: File[]) {
  if (
    files.length > 8 ||
    files.reduce((sum, file) => sum + file.size, 0) > 655360
  )
    throw new Error(t("attachLimit"));
  return await Promise.all(files.map(attachment));
}
async function submit(): Promise<void> {
  const draft = prompt.value;
  if (draft.sending || menu.value?.accept()) return;
  draft.sending = true;
  const outgoing = {
    id: crypto.randomUUID(),
    text: (
      draft.text.trim() || draft.files.map((file) => file.name).join(", ")
    ).slice(0, 16384),
    accepted: false,
  };
  draft.outgoing = outgoing;
  await attempt(send);
  if (!outgoing.accepted) delete draft.outgoing;
  draft.sending = false;
}
async function stop(): Promise<void> {
  await attempt(async () => {
    await request("/turns/stop", { thread: thread.value });
  });
}
</script>
<template>
  <div
    class="relative"
    @keydown.capture="menu?.keydown($event)"
    @input="menu?.inspect($event)"
    @click="menu?.inspect($event)"
    @focusout="onBlur"
  >
    <PromptMenu ref="menu" :textarea="composer?.textareaRef" :levels="levels" />
    <UChatPrompt
      ref="composer"
      v-model="prompt.text"
      aria-autocomplete="list"
      :aria-controls="menu?.option ? 'prompt-menu' : undefined"
      :aria-activedescendant="menu?.option"
      :files="prompt.files"
      :maxrows="6"
      :placeholder="t('placeholder')"
      status="ready"
      :disabled="
        !model || !selected || !info?.account || prompt.sending || menu?.busy
      "
      accept="image/png,image/jpeg,image/webp,text/*,.ts,.vue,.py,.json,.md,.js"
      @update:files="prompt.files = $event ?? []"
      @submit="submit"
    >
      <template #header
        ><UAlert
          v-if="model && !selected"
          color="warning"
          variant="soft"
          :title="t('modelUnavailable')"
        />
        <UAlert
          v-if="conversation?.routing"
          color="warning"
          variant="soft"
          :title="
            t('modelRerouted') +
            ': ' +
            conversation.routing.fromModel +
            ' → ' +
            conversation.routing.toModel
          "
        />
      </template>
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
            :disabled="active"
          />
          <USelect
            v-if="levels.length"
            v-model="effort"
            :items="levels"
            size="xs"
            variant="ghost"
            :aria-label="t('reasoning')"
            :disabled="active"
          />
          <UButton
            v-if="info?.modes.includes('plan')"
            size="xs"
            :variant="mode === 'plan' ? 'soft' : 'ghost'"
            icon="i-lucide-list-checks"
            :disabled="active"
            @click="mode = mode === 'plan' ? 'default' : 'plan'"
            >{{ t("planChat") }}</UButton
          >
          <UButton
            size="xs"
            variant="ghost"
            icon="i-lucide-sparkles"
            @click="pane = pane === 'skills' ? '' : 'skills'"
            >{{ t("skillsChat") }}</UButton
          >
          <UButton
            size="xs"
            variant="ghost"
            icon="i-lucide-lock-keyhole"
            @click="pane = pane === 'permissions' ? '' : 'permissions'"
            >{{ t("permissionsChat") }}</UButton
          >
          <UButton
            size="xs"
            variant="ghost"
            icon="i-lucide-plug"
            @click="pane = pane === 'mcp' ? '' : 'mcp'"
            >MCP</UButton
          >
          <UButton
            v-if="thread"
            size="xs"
            variant="ghost"
            color="neutral"
            icon="i-lucide-history"
            :aria-label="t('searchPrompts')"
            :title="t('searchPrompts') + ' · Ctrl+R'"
            @click="menu?.searchHistory()"
          />
          <UButton
            v-for="app in prompt.apps"
            :key="app.id"
            size="xs"
            variant="soft"
            trailing-icon="i-lucide-x"
            @click="removeApp(app)"
            >{{ app.name }}</UButton
          >
          <UButton
            v-for="skill in prompt.skills"
            :key="skill.path"
            size="xs"
            variant="soft"
            trailing-icon="i-lucide-x"
            @click="removeSkill(skill.path)"
            >${{ skill.name }}</UButton
          >
        </div>
        <UButton
          v-if="active"
          icon="i-lucide-square"
          color="neutral"
          variant="outline"
          :aria-label="t('stopChat')"
          :title="t('stopChat')"
          loading-auto
          @click="stop"
        />
        <UChatPromptSubmit
          status="ready"
          :loading="prompt.sending"
          :disabled="
            !info?.account ||
            !model ||
            (!prompt.files.length && !prompt.text.trim())
          "
          :aria-label="t('sendChat')"
        />
      </template>
    </UChatPrompt>
  </div>
</template>
