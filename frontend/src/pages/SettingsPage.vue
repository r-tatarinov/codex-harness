<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { state, workspaceName } from "../app";
import InterfaceSettings from "../components/InterfaceSettings.vue";
import SettingsActions from "../components/SettingsActions.vue";
import AnalyzerSelection from "../components/AnalyzerSelection.vue";
import DependencyOptions from "../components/DependencyOptions.vue";
import EnvironmentInfo from "../components/EnvironmentInfo.vue";
import ProfileChoice from "../components/ProfileChoice.vue";
import ProjectStack from "../components/ProjectStack.vue";
import ProjectFields from "../components/ProjectFields.vue";
import ProjectMemory from "../agent/ProjectMemory.vue";
import OrchestrationSettings from "../agent/orchestration/OrchestrationSettings.vue";
import PermissionsEditor from "../agent/PermissionsEditor.vue";
import SkillsPanel from "../agent/SkillsPanel.vue";
import McpPanel from "../agent/McpPanel.vue";
import { t } from "../i18n";

const route = useRoute();
const router = useRouter();

const globalScope = computed(() => state.draft.global_scope);
const tabs = computed(() => [
  { label: t("checkLanguages"), value: "stack", slot: "stack" },
  { label: t("profile"), value: "profile", slot: "profile" },
  { label: t("analyzers"), value: "analyzers", slot: "analyzers" },
  { label: t("dependencies"), value: "dependencies", slot: "dependencies" },
  { label: t("gates"), value: "gates", slot: "gates" },
  { label: t("orchestration"), value: "orchestration", slot: "orchestration" },
  { label: t("permissionsChat"), value: "permissions", slot: "permissions" },
  { label: t("skillsChat"), value: "skills", slot: "skills" },
  { label: t("mcpTitle"), value: "mcp", slot: "mcp" },
  ...(globalScope.value
    ? []
    : [{ label: t("memoryChat"), value: "memory", slot: "memory" }]),
  { label: t("interface"), value: "interface", slot: "interface" },
]);
const tab = computed(
  () =>
    tabs.value.find((item) => item.value === route.query.tab)?.value ?? "stack",
);
const locked = computed(
  () => state.busy || state.operation.status === "running",
);
const installing = ref(false);
const environment = ref(route.query.tab === "environment");
const actions = ref<InstanceType<typeof SettingsActions>>();
async function install(): Promise<void> {
  installing.value = true;
  await actions.value?.review("packages");
  installing.value = false;
}
async function select(value: string | number): Promise<void> {
  await router.replace({ query: { tab: value } });
}
</script>
<template>
  <div class="mx-auto w-full max-w-5xl text-sm space-y-4">
    <header class="flex items-center justify-between flex-wrap gap-2">
      <div>
        <h1 class="font-semibold text-lg text-highlighted wrap-anywhere">
          {{ workspaceName }}
        </h1>
        <p class="text-muted wrap-anywhere">
          {{ globalScope ? t("trustedScope") : state.project.root }}
        </p>
      </div>
      <UModal v-model:open="environment" :title="t('wEnvironment')">
        <UButton
          color="neutral"
          variant="outline"
          icon="i-lucide-monitor"
          :label="t('wEnvironment')"
        />
        <template #body><EnvironmentInfo /></template>
      </UModal>
    </header>
    <fieldset class="min-w-0" :aria-busy="locked" :disabled="locked">
      <USelect
        :model-value="tab"
        :items="tabs"
        :aria-label="t('settings')"
        class="sm:hidden w-full"
        @update:model-value="select"
      />
      <UTabs
        :model-value="tab"
        :items="tabs"
        variant="link"
        class="w-full min-w-0"
        :ui="{
          list: 'hidden sm:flex sticky -top-6 z-10 bg-default overflow-x-auto overflow-y-hidden justify-start',
          trigger: 'grow-0 shrink-0 px-3',
          indicator: 'bottom-0',
          content: 'pt-4 min-w-0 space-y-4',
        }"
        @update:model-value="select"
      >
        <template #stack><ProjectStack /></template>
        <template #profile><ProfileChoice compact /></template>
        <template #analyzers>
          <p class="text-muted">
            {{ globalScope ? t("globalTools") : t("wToolChoice") }}
          </p>
          <AnalyzerSelection />
        </template>
        <template #dependencies
          ><DependencyOptions
            :loading="installing && state.busy"
            @install="install"
        /></template>
        <template #gates><ProjectFields /></template>
        <template #skills
          ><SkillsPanel :key="state.project.id" :workspace="state.project.id"
        /></template>
        <template #orchestration
          ><OrchestrationSettings
            :key="state.project.id"
            :workspace="state.project.id"
        /></template>
        <template #permissions
          ><PermissionsEditor
            :key="state.project.id"
            :workspace="state.project.id"
        /></template>
        <template #mcp
          ><McpPanel :key="state.project.id" :workspace="state.project.id"
        /></template>
        <template #memory
          ><p class="text-muted">{{ t("instant") }}</p>
          <ProjectMemory :workspace="state.project.id"
        /></template>
        <template #interface
          ><p class="text-muted">{{ t("instant") }}</p>
          <InterfaceSettings
        /></template>
      </UTabs>
    </fieldset>
    <SettingsActions
      v-if="!['permissions', 'skills', 'mcp', 'orchestration'].includes(tab)"
      ref="actions"
    />
  </div>
</template>
