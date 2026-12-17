<script setup lang="ts">
import { computed, ref } from "vue";
import { t } from "../i18n";
import { prompt, target, thread } from "./chat";
import PermissionsEditor from "./PermissionsEditor.vue";

const scope = ref("chat");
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
      :key="scope + thread + workspace"
      :workspace="workspace"
      v-bind="scope === 'chat' && thread ? { thread } : {}"
      :draft="scope === 'chat' && !thread"
      :selection="prompt.access"
      @save="prompt.access = $event"
    />
  </div>
</template>
