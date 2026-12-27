<script setup lang="ts">
import {
  computed,
  defineAsyncComponent,
  nextTick,
  onMounted,
  ref,
  watch,
} from "vue";
import { useMediaQuery } from "@vueuse/core";
import { loadWorkspaces, state, workspaces } from "../app";
import { t } from "../i18n";
import { launchChat, request } from "../api";
import {
  thread,
  info,
  initialize,
  conversation,
  issue,
  attempt,
  active,
  pane,
  currentTitle,
  select,
  target,
  archived,
  threads,
  prompt,
  mode,
  model,
  effort,
} from "./chat";
import { useStream } from "./stream";
import ChatFeed from "./ChatFeed.vue";
import ChatQuestions from "./ChatQuestions.vue";
import AgentActivity from "./orchestration/AgentActivity.vue";
import AgentPrompt from "./AgentPrompt.vue";
import ChatUsage from "./ChatUsage.vue";
import AgentApproval from "./AgentApproval.vue";
import MetricsBar from "./MetricsBar.vue";
const ReviewPanel = defineAsyncComponent(() => import("./ReviewPanel.vue"));
const AgentSettings = defineAsyncComponent(() => import("./AgentSettings.vue"));
const SkillsPanel = defineAsyncComponent(() => import("./SkillsPanel.vue"));
const ChatMcp = defineAsyncComponent(() => import("./ChatMcp.vue"));
const ChatPermissions = defineAsyncComponent(
  () => import("./ChatPermissions.vue"),
);
const narrow = useMediaQuery("(max-width: 950px)");
async function compose(): Promise<void> {
  pane.value = "";
  await nextTick();
  document.querySelector<HTMLTextAreaElement>("main textarea")?.focus();
}
const online = useStream();
const pending = computed(() =>
  Object.keys(conversation.value?.questions ?? {}),
);
const questionCount = computed(() =>
  Object.values(conversation.value?.questions ?? {}).reduce(
    (total, group) => total + Object.keys(group).length,
    0,
  ),
);
watch(pending, (ids, previous) => {
  if (narrow.value && ids.some((id) => !previous.includes(id))) pane.value = "";
});
const dismissedPlans = ref(new Map<string, string>());
const proposed = computed(() => conversation.value?.proposal ?? "");
const decision = computed(
  () =>
    proposed.value &&
    !active.value &&
    dismissedPlans.value.get(thread.value) !== proposed.value,
);
const shared = computed(
  () =>
    conversation.value?.parallel ??
    (target.value !== "global" &&
      threads.value.some(
        (chat) =>
          chat.workspace === target.value &&
          chat.id !== thread.value &&
          chat.active,
      )),
);
async function declinePlan(): Promise<void> {
  dismissedPlans.value.set(thread.value, proposed.value);
  mode.value = "plan";
  await compose();
}
async function implementPlan(): Promise<void> {
  const current = thread.value;
  const draft = prompt.value;
  if (draft.sending || !decision.value) return;
  draft.sending = true;
  await attempt(async () => {
    await request("/turns/start", {
      thread: current,
      plan: proposed.value,
      text: t("implementPlanPrompt"),
      model: model.value,
      effort: effort.value,
      manual: !!draft.selection,
      mode: "default",
      files: [],
    });
    if (thread.value === current) mode.value = "default";
  });
  draft.sending = false;
}
const actions = [
  { value: "changes", label: "changesChat", icon: "i-lucide-git-compare" },
  { value: "quality", label: "qualityChat", icon: "i-lucide-shield-check" },
  { value: "memory", label: "memoryChat", icon: "i-lucide-brain" },
  { value: "goal", label: "goalChat", icon: "i-lucide-target" },
  { value: "skills", label: "skillsChat", icon: "i-lucide-sparkles" },
  { value: "mcp", label: "mcpTitle", icon: "i-lucide-plug" },
  {
    value: "permissions",
    label: "permissionsChat",
    icon: "i-lucide-lock-keyhole",
  },
] as const;
function selectLaunchChat(): void {
  const workspace = launchChat.get("workspace");
  if (
    workspace &&
    (workspace === state.project.id ||
      (state.project.id === "global" &&
        workspaces.value.some((entry) => entry.id === workspace)))
  ) {
    select(workspace, launchChat.get("thread") ?? "");
  }
  launchChat.delete("workspace");
  launchChat.delete("thread");
}
onMounted(async () => {
  if (state.project.id !== "global" && target.value !== state.project.id)
    select(state.project.id);
  if (!target.value) select(state.project.id);
  if (state.project.id === "global") await attempt(loadWorkspaces);
  selectLaunchChat();
  if (!info.value) await initialize();
});
const title = computed(() => currentTitle.value ?? t("newChat"));
const projectName = computed(() => {
  if (target.value === "global") return t("writeScope");
  if (target.value === state.project.id) return state.project.name;
  return workspaces.value.find((p) => p.id === target.value)?.name ?? "";
});
const warning = ref(false);
watch(
  [target, () => !!info.value],
  async ([workspace, status]) => {
    warning.value = false;
    if (!status || !workspace || workspace === "global") return;
    await attempt(async () => {
      const hooks = await request("/agent/hooks", { workspace });
      if (workspace === target.value) warning.value = hooks.review;
    });
  },
  { immediate: true },
);
</script>
<template>
  <div class="flex flex-1 min-h-0 gap-4">
    <div v-show="!narrow || !pane" class="min-w-0 flex-1 flex flex-col gap-2">
      <div class="flex gap-2 items-center border-b border-default pb-2">
        <div class="flex-1 min-w-0">
          <h2 class="truncate font-semibold text-sm text-highlighted">
            {{ title }}
          </h2>
          <p class="text-xs text-muted truncate">
            {{ projectName }}
            <span v-if="online" :class="{ 'text-primary': active }"
              >· {{ t(active ? "working" : "liveChat") }}</span
            >
          </p>
        </div>
        <UBadge v-if="pending.length" color="warning" variant="subtle">{{
          t("questionsChat") + " · " + questionCount
        }}</UBadge>
        <UTooltip
          v-for="action in actions"
          :key="action.value"
          :text="t(action.label)"
        >
          <UButton
            :icon="action.icon"
            :aria-label="t(action.label)"
            :variant="pane === action.value ? 'soft' : 'ghost'"
            :color="pane === action.value ? 'primary' : 'neutral'"
            :aria-pressed="pane === action.value"
            @click="pane = pane === action.value ? '' : action.value"
            >{{ narrow || pane ? "" : t(action.label) }}</UButton
          >
        </UTooltip>
      </div>
      <UAlert
        v-if="issue"
        color="error"
        variant="subtle"
        :title="issue"
        close
        @update:open="issue = ''"
        ><template #actions
          ><UButton loading-auto size="xs" @click="initialize">{{
            t("retryChat")
          }}</UButton></template
        ></UAlert
      >
      <UAlert
        v-if="info && !info.account"
        color="warning"
        variant="soft"
        :title="t('signInCodex')"
        ><template #actions
          ><UButton loading-auto @click="initialize">{{
            t("retryChat")
          }}</UButton></template
        ></UAlert
      >
      <UAlert
        v-if="warning"
        color="warning"
        variant="subtle"
        :title="t('checkHookTrust')"
      />
      <UAlert
        v-if="shared"
        color="warning"
        variant="subtle"
        :title="t('parallelChat')"
      />
      <UProgress
        v-if="!issue && (!info || (thread && !conversation))"
        size="xs"
        :aria-label="t('loading')"
      />
      <div
        v-if="!thread"
        class="flex-1 min-h-0 overflow-auto flex flex-col justify-center items-center text-center gap-3"
      >
        <img src="/harness.svg" alt="" class="size-10" />
        <h2 class="text-2xl tracking-tight font-semibold text-highlighted">
          {{ t("startChat") }}
        </h2>
        <p class="text-sm text-muted max-w-lg">
          {{ target === "global" ? t("chatIntro") : projectName }}
        </p>
      </div>
      <ChatFeed v-else-if="conversation" :key="thread" />
      <div v-else class="flex-1" />
      <div class="mx-auto w-full max-w-3xl">
        <div
          v-if="prompt.outgoing"
          class="flex flex-col items-end mb-2"
          aria-live="polite"
        >
          <div
            class="rounded-lg bg-elevated px-3 py-2 max-h-32 overflow-auto text-sm whitespace-pre-wrap max-w-full"
          >
            {{ prompt.outgoing.text }}
          </div>
          <span class="text-xs text-muted flex items-center gap-1 mt-1"
            ><UIcon
              v-if="!prompt.outgoing.accepted"
              name="i-lucide-loader-circle"
              class="animate-spin"
            />{{
              t(prompt.outgoing.accepted ? "sentChat" : "sendingChat")
            }}</span
          >
        </div>
        <div
          v-if="active"
          role="status"
          class="flex gap-2 items-center text-sm text-muted py-2"
        >
          <UIcon name="i-lucide-loader-circle" class="animate-spin" />{{
            t("thinkingChat")
          }}
        </div>
        <div
          v-if="pending.length || conversation?.approvals.length"
          class="max-h-[38dvh] overflow-auto space-y-3 mb-2"
        >
          <section
            v-if="pending.length"
            class="rounded-lg ring ring-warning/50 p-3 divide-y divide-default"
            :aria-label="t('questionsChat')"
          >
            <ChatQuestions
              v-for="key in pending"
              :key="thread + key"
              class="py-2"
              :item="key"
            />
          </section>
          <AgentApproval
            v-for="approval in conversation?.approvals"
            :key="thread + approval.key"
            :approval="approval"
          />
        </div>
        <div
          v-if="decision"
          class="flex flex-wrap gap-2 items-center rounded-lg border border-default p-3 mb-2"
        >
          <span class="text-sm grow">{{ t("planReady") }}</span>
          <UButton
            :loading="prompt.sending"
            :disabled="!model || !info?.account"
            @click="implementPlan"
            >{{ t("implementPlan") }}</UButton
          >
          <UButton
            color="neutral"
            variant="outline"
            :disabled="prompt.sending"
            @click="declinePlan"
            >{{ t("declinePlan") }}</UButton
          >
        </div>
        <div v-if="conversation?.plan.length" class="max-h-24 overflow-auto">
          <div
            v-for="step in conversation?.plan"
            :key="step.step"
            class="flex items-center gap-2 py-1 text-sm"
          >
            <UIcon
              :name="
                step.status === 'completed'
                  ? 'i-lucide-circle-check'
                  : 'i-lucide-circle'
              "
              class="text-primary shrink-0"
            />{{ step.step }}
          </div>
        </div>
        <AgentActivity :key="thread" />
        <AgentPrompt
          v-if="!archived || !threads.some((s) => s.id === thread)"
        />
        <ChatUsage />
        <div
          class="flex justify-between gap-2 text-xs text-muted pt-2 flex-wrap"
        >
          <MetricsBar
            v-if="thread && conversation"
            :key="thread"
            :thread="thread"
          /><span>Codex {{ info?.version }} {{ info?.plan }}</span>
        </div>
      </div>
    </div>
    <aside
      v-if="pane"
      class="min-w-0 overflow-auto flex flex-col gap-3"
      :class="narrow ? 'w-full' : 'w-1/2 resize-x border-l border-default pl-3'"
    >
      <div class="flex items-center justify-between">
        <strong>{{
          t(actions.find((a) => a.value === pane)?.label ?? "changesChat")
        }}</strong><UButton
          icon="i-lucide-x"
          :aria-label="t('cancel')"
          color="neutral"
          variant="ghost"
          @click="pane = ''"
        />
      </div>
      <AgentSettings
        v-if="pane === 'memory' || pane === 'goal'"
        :key="pane + thread + target"
        :name="projectName"
      />
      <SkillsPanel
        v-else-if="pane === 'skills'"
        :key="target + thread"
        :workspace="target"
        :thread="thread"
        selectable
      />
      <ChatPermissions
        v-else-if="pane === 'permissions'"
        :key="target + thread"
      />
      <ChatMcp v-else-if="pane === 'mcp'" :key="target + thread" />
      <ReviewPanel v-else-if="thread" :key="thread" />
      <div v-else class="space-y-4 text-sm">
        <p class="text-muted">
          {{ t(pane === "changes" ? "firstChanges" : "firstQuality") }}
        </p>
        <UButton
          v-if="pane === 'quality'"
          to="/diagnostics"
          icon="i-lucide-stethoscope"
          >{{ t("diagnostics") }}</UButton
        >
        <UButton v-else icon="i-lucide-pencil" @click="compose">{{
          t("composeChat")
        }}</UButton>
      </div>
    </aside>
  </div>
</template>
