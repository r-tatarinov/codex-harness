<script setup lang="ts">
import { onMounted, ref } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import { thread, pane, target, conversation, info, addPrompt } from "./chat";
import { items } from "./transcript";
import ProjectMemory from "./ProjectMemory.vue";
const { name } = defineProps<{ name: string }>();
const id = thread.value;
const workspace = target.value;
const notes = pane.value === "memory";
const text = ref("");
const summary = ref("");
const enabled = ref(false);
const budget = ref<number | null>(null);
const saved = ref(false);
const goal = ref("");
const loading = ref(false);
const ready = ref(false);
const error = ref("");
async function perform(action: () => Promise<void>): Promise<void> {
  if (loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    await action();
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}
async function load(): Promise<void> {
  if (notes) text.value = (await request("/memory/notes", { workspace })).text;
  else if (id) {
    const response = await request("/turns/goal", { thread: id });
    text.value = response.goal?.objective ?? "";
    budget.value = response.goal?.tokenBudget ?? null;
    goal.value = response.goal?.status ?? "";
  }
  ready.value = true;
}
onMounted(() => perform(load));
async function save(clear = false): Promise<void> {
  if (notes) await request("/memory/notes", { workspace, text: text.value });
  else if (!id) {
    addPrompt(text.value);
    pane.value = "";
    return;
  } else {
    const response = await request("/turns/goal", {
      thread: id,
      objective: clear ? "" : text.value,
      budget: budget.value ?? null,
    });
    goal.value = response.goal?.status ?? "";
    if (clear) text.value = "";
  }
  saved.value = true;
}
async function toggle(value: boolean): Promise<void> {
  if (value && !window.confirm(t("nativeWarn"))) return;
  await perform(async () => {
    summary.value =
      (await request("/memory/native", { thread: id, enabled: value }))
        .summary ?? "";
    if (thread.value === id && conversation.value)
      conversation.value.memory = value;
  });
}
async function readSummary(): Promise<void> {
  summary.value =
    (await request("/memory/summary", { thread: id })).summary ??
    t("noSummary");
}
</script>
<template>
  <div class="space-y-4">
    <template v-if="notes">
      <ProjectMemory
        v-if="workspace !== 'global'"
        :workspace="workspace"
        @change="
          enabled = $event;
          summary = '';
        "
      />
      <USwitch
        v-else-if="
          conversation && items.length && info?.memory.v2Ready !== undefined
        "
        :model-value="conversation.memory"
        :disabled="!!conversation.active || loading"
        :label="t('nativeChat')"
        @update:model-value="toggle"
      />
      <p v-else class="text-sm text-muted">{{ t("generalMemoryHint") }}</p>
      <UButton
        v-if="
          (enabled || (conversation?.memory && workspace === 'global')) &&
          conversation &&
          items.length
        "
        variant="outline"
        loading-auto
        @click="perform(readSummary)"
        >{{ t("readSummary") }}</UButton
      >
      <p v-if="summary" class="whitespace-pre-wrap text-sm wrap-anywhere">
        {{ summary }}
      </p>
      <USeparator />
      <h3 class="font-semibold text-sm">
        {{
          workspace === "global"
            ? t("globalNotes")
            : t("projectNotes") + " · " + name
        }}
      </h3>
      <p class="text-sm text-muted">
        {{ t("notesChat") }} {{ workspace === "global" ? t("sharedChat") : "" }}
      </p>
    </template>
    <p v-else-if="!id" class="text-sm text-muted">{{ t("firstGoal") }}</p>
    <UAlert v-if="error" color="error" variant="soft" :title="error" />
    <UProgress v-if="loading && !ready" :aria-label="t('loading')" />
    <UButton v-else-if="!ready" loading-auto @click="perform(load)">{{
      t("retry")
    }}</UButton>
    <template v-if="ready">
      <UBadge v-if="goal">{{ goal }}</UBadge>
      <UTextarea
        v-model="text"
        class="w-full"
        :rows="8"
        :disabled="loading"
        :aria-label="t(notes ? 'memoryChat' : 'goalChat')"
        @update:model-value="saved = false"
      />
      <UFormField v-if="!notes && id" :label="t('goalBudget')"
        ><UInputNumber
          :model-value="budget"
          :min="1"
          @update:model-value="
            budget = $event ?? null;
            saved = false;
          "
      /></UFormField>
      <UButton
        block
        loading-auto
        :disabled="loading || (!notes && !text.trim())"
        @click="perform(save)"
        >{{
          !notes && !id ? t("askChat") : t(saved ? "chatSaved" : "save")
        }}</UButton
      >
      <UButton
        v-if="!notes && goal"
        :disabled="loading"
        color="error"
        variant="outline"
        loading-auto
        @click="perform(() => save(true))"
        >{{ t("goalClear") }}</UButton
      >
    </template>
  </div>
</template>
