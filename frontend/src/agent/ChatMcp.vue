<script setup lang="ts">
import { computed, ref } from "vue";
import { target, thread } from "./chat";
import { t } from "../i18n";
import McpPanel from "./McpPanel.vue";
const scope = ref("chat");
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
    /><McpPanel
      :key="scope + thread + target"
      :workspace="scope === 'global' ? 'global' : target"
      v-bind="scope === 'chat' ? { thread } : {}"
      :chat="scope === 'chat'"
    />
  </div>
</template>
