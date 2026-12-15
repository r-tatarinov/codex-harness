<script setup lang="ts">
import { ref } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import { thread, attempt } from "./chat";
import type { Approval } from "./types";
const { approval } = defineProps<{ approval: Approval }>();
const answers = ref<Record<string, string>>({});
async function reply(accept: boolean): Promise<void> {
  await attempt(async () => {
    await request("/approvals/respond", {
      thread: thread.value,
      key: approval.key,
      accept,
      answers: answers.value,
    });
  });
}
</script>
<template>
  <div
    class="ring ring-warning/50 rounded-md p-3 space-y-2 mb-2 overflow-auto max-h-80"
  >
    <h3 class="font-semibold">
      {{ t("pendingChat") }} · {{ approval.method }}
    </h3>
    <p>{{ approval.data.reason ?? approval.data.message }}</p>
    <UFormField
      v-for="question in approval.data.questions"
      :key="question.id"
      :label="question.header"
      :description="question.question"
    >
      <UInput
        :model-value="answers[question.id] ?? ''"
        class="w-full"
        @update:model-value="answers[question.id] = String($event)"
      />
      <UButton
        v-for="option in question.options"
        :key="option.label"
        variant="subtle"
        class="m-1"
        :aria-description="option.description"
        @click="answers[question.id] = option.label"
        >{{ option.label }}</UButton
      >
    </UFormField>
    <UFormField
      v-for="(field, key) in approval.data.requestedSchema?.properties"
      :key="key"
      :label="key"
      :description="field.description ?? ''"
      ><UInput
        :model-value="answers[key] ?? ''"
        @update:model-value="answers[key] = String($event)"
    /></UFormField>
    <pre
      v-if="!approval.data.questions"
      class="text-xs wrap-anywhere whitespace-pre-wrap"
      >{{
        approval.data.command ?? JSON.stringify(approval.data, null, 2)
      }}</pre>
    <UButton v-if="approval.canAccept" loading-auto @click="reply(true)">{{
      t("approveChat")
    }}</UButton>
    <p v-else class="text-sm text-muted">{{ t("generalRestriction") }}</p>
    <UButton
      color="neutral"
      variant="ghost"
      loading-auto
      @click="reply(false)"
      >{{ t("rejectChat") }}</UButton
    >
  </div>
</template>
