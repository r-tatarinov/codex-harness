<script setup lang="ts">
import { computed, ref } from "vue";
import { loadWorkspaces, state, workspaceName, workspaces } from "../app";
import { t } from "../i18n";

const emit = defineEmits<{ select: [id: string]; connect: [] }>();
const open = ref(false);
const loading = ref(false);
const items = computed(() => [
  [{ id: "global", label: t("wGlobal"), icon: "i-lucide-globe" }],
  workspaces.value.map(({ id, name, root }) => ({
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
    await loadWorkspaces();
  } catch (error) {
    state.error = error instanceof Error ? error.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}

function connectProject(): void {
  open.value = false;
  emit("connect");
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
    <span class="truncate max-[390px]:sr-only">{{ workspaceName }}</span>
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
</template>
