<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useTimeoutPoll, watchDebounced } from "@vueuse/core";
import { state, workspaces } from "../app";
import { t } from "../i18n";
import type { Thread } from "./types";
import {
  threads,
  thread,
  archived,
  search,
  select,
  cursor,
  target,
  attempt,
  list,
  manage,
  info,
  openWindow,
} from "./chat";
const emit = defineEmits<{ select: []; connect: [] }>();
const project = state.project;
const groups = computed(() =>
  project.id === "global" ? [project, ...workspaces.value] : [project],
);
const folded = ref<Record<string, boolean>>({});
const grouped = computed(() =>
  groups.value.map((group) => ({
    ...group,
    items: threads.value.filter((s) => s.workspace === group.id),
  })),
);
function choose(id: string, key = ""): void {
  if (!key) {
    archived.value = false;
    search.value = "";
  }
  select(id, key);
  emit("select");
}
function actions(entry: Thread) {
  return [
    {
      label: t("appWindow"),
      icon: "i-lucide-panels-top-left",
      onSelect: () => openWindow(entry.workspace, entry.id),
    },
    {
      label: t("renameChat"),
      icon: "i-lucide-pencil",
      onSelect: () => manage(entry, "rename"),
    },
    {
      label: archived.value ? t("restoreChat") : t("archiveChat"),
      icon: "i-lucide-archive",
      onSelect: () => manage(entry, archived.value ? "restore" : "archive"),
    },
    {
      label: t("deleteChat"),
      icon: "i-lucide-trash",
      onSelect: () => manage(entry, "delete"),
    },
  ];
}
onMounted(async () => {
  if (info.value && !threads.value.length) await attempt(() => list());
});
useTimeoutPoll(async () => {
  if (
    threads.value.some((s) => s.active && s.id !== thread.value) &&
    !document.hidden
  )
    await attempt(() => list());
}, 10000);
watchDebounced(search, () => attempt(() => list()), { debounce: 350 });
watch(archived, () => attempt(() => list()));
</script>
<template>
  <div class="flex flex-col min-h-0 flex-1 gap-2">
    <UButton
      icon="i-lucide-square-pen"
      :label="t('newChat')"
      block
      @click="choose(target || project.id)"
    />
    <UButton
      icon="i-lucide-folder-plus"
      :label="t('addProject')"
      color="neutral"
      variant="ghost"
      :disabled="
        state.busy || state.checking || state.operation.status === 'running'
      "
      @click="emit('connect')"
    />
    <UButton
      icon="i-lucide-panels-top-left"
      :label="t('appWindow')"
      color="neutral"
      variant="ghost"
      loading-auto
      @click="openWindow(target || project.id, thread)"
    />
    <UInput
      v-model="search"
      icon="i-lucide-search"
      :placeholder="t('historySearch')"
      size="sm"
    />
    <div class="overflow-y-auto grow min-h-32">
      <div v-for="group in grouped" :key="group.id" class="mb-2">
        <div class="flex items-center">
          <UButton
            class="grow min-w-0"
            :ui="{ label: 'truncate' }"
            color="neutral"
            :variant="target === group.id ? 'soft' : 'ghost'"
            size="sm"
            :icon="
              folded[group.id]
                ? 'i-lucide-chevron-right'
                : 'i-lucide-chevron-down'
            "
            :aria-description="group.root"
            :title="group.root"
            :label="group.id === 'global' ? t('generalChat') : group.name"
            @click="folded[group.id] = !folded[group.id]"
          />
          <UButton
            icon="i-lucide-plus"
            color="neutral"
            variant="ghost"
            size="xs"
            :aria-label="t('newChat') + ' ' + group.name"
            @click="choose(group.id)"
          />
        </div>
        <template v-if="!folded[group.id]">
          <div
            v-for="entry in group.items"
            :key="entry.id"
            class="flex gap-0.5 items-center pl-2"
          >
            <UIcon
              v-if="entry.waiting || entry.active"
              :name="
                entry.waiting ? 'i-lucide-circle-alert' : 'i-lucide-loader'
              "
              class="text-primary shrink-0 size-3"
            />
            <UButton
              class="min-w-0 flex-1"
              :aria-description="entry.title"
              :ui="{ label: 'truncate' }"
              size="sm"
              color="neutral"
              :variant="thread === entry.id ? 'subtle' : 'ghost'"
              :label="entry.title || entry.id"
              @click="choose(entry.workspace, entry.id)"
            />
            <UDropdownMenu :items="actions(entry)"
              ><UButton
                icon="i-lucide-ellipsis"
                :aria-label="t('actions')"
                size="xs"
                variant="ghost"
                color="neutral"
            /></UDropdownMenu>
          </div>
        </template>
      </div>
      <UButton
        v-if="cursor"
        :label="t('older')"
        block
        variant="ghost"
        loading-auto
        @click="attempt(() => list(true))"
      />
    </div>
    <UCheckbox
      :model-value="archived"
      :label="t('archivedChats')"
      class="py-2 border-b border-default"
      @update:model-value="archived = $event === true"
    />
  </div>
</template>
