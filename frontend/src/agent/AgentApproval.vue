<script setup lang="ts">
import { computed, ref } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import { thread, attempt, conversation } from "./chat";
import { agentName } from "./orchestration/labels";
import type { Approval } from "./types";
import ChatQuestions from "./ChatQuestions.vue";
const { approval } = defineProps<{ approval: Approval }>();
const agent = computed(() =>
  conversation.value?.agents.find((node) => node.id === approval.data.threadId),
);
const answers = ref<Record<string, string>>({});
async function reply(accept: boolean, decision?: string): Promise<void> {
  await attempt(async () => {
    await request("/approvals/respond", {
      thread: thread.value,
      key: approval.key,
      accept,
      answers: answers.value,
      decision,
    });
  });
}
</script>
<template>
  <div
    class="ring ring-warning/50 rounded-md p-3 space-y-2 mb-2 overflow-auto max-h-80"
  >
    <UBadge
      v-if="agent"
      color="neutral"
      variant="subtle"
      icon="i-lucide-network"
      >{{ agentName(agent) }}</UBadge
    >
    <ChatQuestions
      v-if="approval.method === 'item/tool/requestUserInput'"
      :approval="approval"
    />
    <template v-else>
      <h3 class="font-semibold">
        {{ t("pendingChat") }} · {{ approval.method }}
      </h3>
      <p>{{ approval.data.reason ?? approval.data.message }}</p>
      <UFormField
        v-for="(field, key) in approval.data.requestedSchema?.properties"
        :key="key"
        :label="key"
        :description="field.description ?? ''"
        ><UInput
          :model-value="answers[key] ?? ''"
          @update:model-value="answers[key] = String($event)"
      /></UFormField>
      <pre class="text-xs wrap-anywhere whitespace-pre-wrap">{{
        approval.data.command ?? JSON.stringify(approval.data, null, 2)
      }}</pre>
      <template v-if="approval.choices.length">
        <div
          v-for="choice in approval.choices"
          :key="choice.id"
          class="space-y-1"
        >
          <pre
            v-if="choice.detail"
            class="text-xs whitespace-pre-wrap wrap-anywhere"
            >{{ choice.detail }}</pre>
          <UButton
            loading-auto
            color="neutral"
            variant="outline"
            @click="reply(false, choice.id)"
            >{{ t(choice.label) }}</UButton
          >
        </div>
      </template>
      <template v-else-if="approval.method === 'mcpServer/elicitation/request'">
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
      </template>
      <p v-else class="text-sm text-muted">
        {{ t(approval.canAccept ? "noApprovalChoices" : "generalRestriction") }}
      </p>
    </template>
  </div>
</template>
