<script setup lang="ts">
import { computed, ref, onMounted } from "vue";
import { state, run } from "../app";
import { request } from "../api";
import { t } from "../i18n";
import { thread, target, currentTitle } from "./chat";
import ResourceTable from "./ResourceTable.vue";
import StoragePanel from "./StoragePanel.vue";
const project = state.project;
const scope = ref(project.id);
const projectName = ref(project.name);
const tabs = computed(() => [
  {
    label: project.id === "global" ? t("wGlobal") : project.name,
    value: project.id,
  },
  ...(target.value && target.value !== project.id && target.value !== "global"
    ? [{ label: projectName.value, value: target.value }]
    : []),
  ...(thread.value ? [{ label: t("sessionChat"), value: "session" }] : []),
]);
const selected = computed(() =>
  scope.value === "session"
    ? { thread: thread.value }
    : { workspace: scope.value },
);
onMounted(async () => {
  if (project.id !== "global" || !target.value || target.value === "global")
    return;
  await run(async () => {
    projectName.value =
      (await request("/projects")).find((p) => p.id === target.value)?.name ??
      t("workspace");
  });
});
</script>
<template>
  <div class="mx-auto max-w-6xl w-full min-w-0 space-y-5">
    <UTabs
      v-if="tabs.length > 1"
      :model-value="scope"
      :items="tabs"
      :content="false"
      variant="link"
      class="max-w-xl"
      @update:model-value="scope = String($event)"
    />
    <h2 v-else class="flex items-center gap-2 font-semibold text-highlighted">
      <UIcon
        :name="scope === 'global' ? 'i-lucide-globe' : 'i-lucide-folder-git-2'"
      />{{ tabs[0]?.label }}
    </h2>
    <ResourceTable :key="scope" :scope="selected" />
    <USeparator />
    <section v-if="scope === 'session'" class="space-y-2">
      <h3 class="font-semibold">{{ t("storageChat") }}</h3>
      <p class="text-sm text-muted">{{ t("sessionStorage") }}</p>
      <UButton to="/chat" icon="i-lucide-message-square" variant="outline">{{
        currentTitle || t("chat")
      }}</UButton>
    </section>
    <StoragePanel v-else :key="scope" :workspace="scope" />
  </div>
</template>
