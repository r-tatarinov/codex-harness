<script setup lang="ts">
import { computed, reactive } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import {
  type AnswerDraft,
  answerDrafts,
  attempt,
  conversation,
  turnOptions,
  prompt,
  thread,
} from "./chat";
import type { Approval, InputQuestion } from "./types";

const { item = "", approval = null } = defineProps<{
  item?: string;
  approval?: Approval | null;
}>();
const current = thread.value;
const key = JSON.stringify([
  current,
  item,
  approval?.data.threadId,
  approval?.data.itemId ?? approval?.key,
]);
const draft =
  answerDrafts.get(key) ??
  reactive<AnswerDraft>({
    fields: new Map(),
    busy: false,
  });
const questions = computed<InputQuestion[]>(() => {
  if (approval) return approval.data.questions ?? [];
  const pending = conversation.value?.questions[item] ?? {};
  return Object.entries(pending).map(([id, question]) => ({
    id,
    question: question.title,
    isOther: true,
    options: question.options?.map((label) => ({ label })) ?? null,
  }));
});
if (!questions.value.some((q) => q.isSecret)) answerDrafts.set(key, draft);
const answers = computed(() =>
  Object.fromEntries(
    questions.value.map(({ id }) => {
      const field = draft.fields.get(id);
      return [id, field?.option ?? field?.text ?? ""];
    }),
  ),
);
const ready = computed(
  () =>
    questions.value.length > 0 &&
    Object.values(answers.value).every((value) => value.trim()),
);

async function submit(accept: boolean): Promise<void> {
  if (draft.busy || (accept && !ready.value)) return;
  draft.busy = true;
  await attempt(async () => {
    const values = accept ? answers.value : {};
    if (approval) {
      await request("/approvals/respond", {
        thread: current,
        key: approval.key,
        accept,
        answers: values,
      });
    } else {
      const input = prompt.value;
      const turn = conversation.value?.active ?? "";
      const speed = input.speed;
      await request("/turns/answer", {
        thread: current,
        item,
        turn,
        answers: values,
        ...turnOptions.value,
      });
      if (!turn && input.speed === speed) delete input.speed;
    }
    answerDrafts.delete(key);
  });
  draft.busy = false;
}
</script>
<template>
  <form class="text-sm space-y-4" @submit.prevent="submit(true)">
    <fieldset
      v-for="question in questions"
      :key="question.id"
      :disabled="draft.busy"
      class="space-y-2 min-w-0"
    >
      <legend
        class="font-medium text-highlighted mb-2 whitespace-pre-wrap wrap-anywhere"
      >
        {{ question.question }}
      </legend>
      <URadioGroup
        v-if="question.options?.length"
        :model-value="draft.fields.get(question.id)?.option ?? ''"
        :items="question.options"
        value-key="label"
        :aria-label="question.question"
        variant="card"
        highlight
        @update:model-value="draft.fields.set(question.id, { option: $event })"
      />
      <UInput
        v-if="!question.options?.length || question.isOther"
        :model-value="draft.fields.get(question.id)?.text ?? ''"
        :type="question.isSecret ? 'password' : 'text'"
        :placeholder="
          t(question.options?.length ? 'customAnswer' : 'answerChat')
        "
        :aria-label="question.question"
        autocomplete="off"
        class="w-full"
        :maxlength="16384"
        @update:model-value="draft.fields.set(question.id, { text: $event })"
      />
    </fieldset>
    <div class="flex flex-wrap gap-2">
      <UButton
        type="submit"
        icon="i-lucide-send"
        :disabled="!ready"
        :loading="draft.busy"
        >{{
          t(
            approval || conversation?.active
              ? "sendAnswers"
              : "continueWithAnswers",
          )
        }}</UButton
      >
      <UButton
        v-if="approval"
        color="neutral"
        variant="ghost"
        :disabled="draft.busy"
        @click="submit(false)"
        >{{ t("rejectChat") }}</UButton
      >
    </div>
  </form>
</template>
