<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { request } from "../api";
import { t } from "../i18n";
import {
  active,
  archived,
  attempt,
  effort,
  info,
  list,
  mode,
  model,
  pane,
  refreshStream,
  select,
  target,
  thread,
  threads,
  cursor,
} from "./chat";
import { available, commandOptions, type Command } from "./promptOptions";
import ChatUsage from "./ChatUsage.vue";
import ChatSpeed from "./ChatSpeed.vue";

defineProps<{ levels: string[] }>();
const title = computed(
  () =>
    commandOptions().find((option) => option.command === dialog.value)
      ?.detail ?? "",
);
const sessions = computed(() => [
  {
    id: "chats",
    items: threads.value.map((entry) => ({
      label: entry.title || entry.id,
      onSelect: () => {
        open.value = false;
        select(entry.workspace, entry.id);
      },
    })),
  },
]);
const emit = defineEmits<{ history: []; mention: [] }>();
const router = useRouter();
const dialog = ref<Command>();
const open = computed({
  get: () => !!dialog.value,
  set: (value) => {
    if (!value) dialog.value = undefined;
  },
});
const custom = ref(false);
const instructions = ref("");
const pending = ref(new Set<string>());
const busy = computed(() => pending.value.has(thread.value));
watch([target, thread], () => {
  open.value = false;
});

async function run(command: Command): Promise<void> {
  open.value = false;
  if (!available(command)) return;
  if (
    ["permissions", "skills", "mcp", "goal", "memory", "quality"].includes(
      command,
    )
  ) {
    pane.value = command;
    return;
  }
  switch (command) {
    case "new":
      archived.value = false;
      select(target.value);
      break;
    case "settings":
      await router.push("/settings");
      break;
    case "history":
      emit("history");
      break;
    case "mention":
      emit("mention");
      break;
    case "plan":
      mode.value = mode.value === "plan" ? "default" : "plan";
      break;
    case "diff":
      pane.value = "changes";
      break;
    default:
      custom.value = false;
      instructions.value = "";
      dialog.value = command;
  }
}
async function execute(): Promise<void> {
  const action = dialog.value;
  if (busy.value || !action || !available(action)) return;
  if (action !== "review" && action !== "fork" && action !== "compact") return;
  const id = thread.value;
  pending.value.add(id);
  open.value = false;
  await attempt(async () => {
    const result = await request("/threads/command", {
      action,
      thread: id,
      instructions: custom.value ? instructions.value : "",
    });
    if (id !== thread.value) return;
    if (action === "fork") {
      select(target.value, result.id);
      await list();
    } else refreshStream.value++;
  });
  pending.value.delete(id);
}
defineExpose({ run, busy });
</script>
<template>
  <UModal v-model:open="open" :title="title">
    <template #body>
      <div v-if="dialog === 'resume'" class="flex flex-col h-[55dvh]">
        <UCommandPalette
          :groups="sessions"
          :placeholder="t('historySearch')"
          class="min-h-0 flex-1"
        />
        <UButton
          v-if="cursor"
          variant="ghost"
          loading-auto
          @click="attempt(() => list(true))"
          >{{ t("moreChats") }}</UButton
        >
      </div>
      <div v-else-if="dialog === 'model'" class="flex gap-2 flex-wrap">
        <USelect
          v-model="model"
          :items="info?.models ?? []"
          value-key="model"
          label-key="displayName"
          :aria-label="t('modelChat')"
          :disabled="active"
        />
        <USelect
          v-if="levels.length"
          v-model="effort"
          :items="levels"
          :aria-label="t('reasoning')"
          :disabled="active"
        />
        <ChatSpeed />
      </div>
      <div v-else-if="dialog === 'status'" class="space-y-3">
        <p>{{ model }} · {{ effort }} · {{ info?.plan }}</p>
        <ChatUsage />
      </div>
      <div v-else-if="dialog === 'help'" class="space-y-2">
        <p class="text-sm text-muted">{{ t("promptHelp") }}</p>
        <UButton
          v-for="item in commandOptions()"
          :key="item.label"
          block
          class="justify-start"
          color="neutral"
          variant="ghost"
          :disabled="!!item.disabled"
          @click="item.command && run(item.command)"
        >
          <span class="font-mono min-w-28 text-left">{{ item.label }}</span>{{
            item.detail
          }}
        </UButton>
      </div>
      <div v-else-if="dialog" class="space-y-3">
        <template v-if="dialog === 'review'">
          <URadioGroup
            v-model="custom"
            :items="[
              { label: t('reviewTarget'), value: false },
              { label: t('customReview'), value: true },
            ]"
          />
          <UTextarea
            v-if="custom"
            v-model="instructions"
            class="w-full"
            :maxlength="4000"
            :placeholder="t('customReview')"
          />
        </template>
        <UButton
          block
          :disabled="active || (custom && !instructions.trim())"
          @click="execute"
          >/{{ dialog }}</UButton
        >
      </div>
    </template>
  </UModal>
</template>
