<script setup lang="ts">
import { computed, ref } from "vue";
import { request } from "../api";
import { state, workspaceName } from "../app";
import { t } from "../i18n";
import { launchCommand } from "../pwa";
import type { ProjectRef } from "../types";

const emit = defineEmits<{ select: [id: string] }>();
const open = ref(false);
const help = ref(false);
const loading = ref(false);
const projects = ref<ProjectRef[]>([]);
const items = computed(() => [
  [{ id: "global", label: t("wGlobal"), icon: "i-lucide-globe" }],
  projects.value.map(({ id, name, root }) => ({
    id,
    label: name,
    description: root,
    icon: "i-lucide-folder-git-2",
  })),
]);

async function load(visible: boolean): Promise<void> {
  if (!visible || loading.value) return;
  loading.value = true;
  try {
    projects.value = await request("/projects");
  } catch (error) {
    state.error = error instanceof Error ? error.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}

function connectProject(): void {
  open.value = false;
  help.value = true;
}
</script>

<template>
  <USelectMenu
    v-model:open="open"
    :model-value="state.project.id"
    :items="items"
    value-key="id"
    :filter-fields="['label', 'description']"
    :search-input="{ placeholder: t('findWorkspace'), icon: 'i-lucide-search' }"
    :icon="
      state.draft.global_scope ? 'i-lucide-globe' : 'i-lucide-folder-git-2'
    "
    :aria-label="t('workspace') + ' · ' + workspaceName"
    :title="state.project.root || t('trustedScope')"
    :disabled="
      state.busy || state.checking || state.operation.status === 'running'
    "
    :loading="loading"
    color="neutral"
    variant="ghost"
    :content="{ align: 'end', collisionPadding: 8 }"
    :ui="{
      content:
        'w-96 max-w-[calc(100vw-1rem)] max-h-[min(26rem,var(--reka-combobox-content-available-height,26rem))]',
      itemDescription: 'font-mono text-xs whitespace-normal wrap-anywhere',
      itemLabel: 'font-medium',
    }"
    class="min-w-0 max-w-40 sm:max-w-60"
    @update:open="load"
    @update:model-value="emit('select', $event)"
  >
    <span class="truncate">{{ workspaceName }}</span>
    <template #content-bottom>
      <div class="border-t border-default p-1">
        <UButton
          color="neutral"
          variant="ghost"
          icon="i-lucide-folder-plus"
          :label="t('addProject')"
          class="w-full"
          @click="connectProject"
        />
      </div>
    </template>
  </USelectMenu>
  <UModal
    v-model:open="help"
    :title="t('addProject')"
    :description="t('trustedList')"
  >
    <template #body>
      <p class="mb-3 text-sm text-muted">{{ t("addHint") }}</p>
      <code class="block rounded-md bg-elevated p-3 text-sm wrap-anywhere"
        >{{ launchCommand }} --cwd /path/to/project</code
      >
    </template>
  </UModal>
</template>
