<script setup lang="ts">
import { computed, ref } from "vue";
import { t } from "../i18n";
import { request } from "../api";
import { attempt, beginThread, target, thread } from "./chat";
import PermissionsEditor from "./PermissionsEditor.vue";

const scope = ref(thread.value ? "chat" : "workspace");
const workspace = computed(() =>
  scope.value === "global" ? "global" : target.value,
);
const options = computed(() => [
  { value: "chat", label: t("source_chat") },
  {
    value: "workspace",
    label: t(target.value === "global" ? "source_user" : "source_project"),
  },
  ...(target.value === "global"
    ? []
    : [{ value: "global", label: t("source_user") }]),
]);
async function create(): Promise<void> {
  await attempt(async () => {
    const selected = target.value;
    const result = await request("/threads/new", { workspace: selected });
    if (selected === target.value) beginThread(result.id, t("newChat"));
  });
}
</script>
<template>
  <div class="space-y-4">
    <USelect
      v-model="scope"
      :items="options"
      class="w-full"
      :aria-label="t('permissionScope')"
    />
    <PermissionsEditor
      v-if="scope !== 'chat' || thread"
      :key="scope + thread + workspace"
      :workspace="workspace"
      v-bind="scope === 'chat' ? { thread } : {}"
    />
    <UButton v-else loading-auto @click="create">{{
      t("configureNewChat")
    }}</UButton>
  </div>
</template>
