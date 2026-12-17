<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import type {
  PermissionScope,
  PermissionView,
  PermissionPreview,
  AccessMode,
} from "./permissionTypes";

const props = defineProps<{
  workspace: string;
  thread?: string;
  draft?: boolean;
  selection?: AccessMode | undefined;
}>();
const emit = defineEmits<{ save: [AccessMode] }>();
const scope = computed<PermissionScope>(() => ({
  workspace: props.workspace,
  thread: props.thread ?? null,
}));
const view = ref<PermissionView>();
const loading = ref(false);
const error = ref("");
const saved = ref(false);
const preview = ref<PermissionPreview>();
const mode = ref<AccessMode | null>(null);
const review = ref(false);
const modeLabels = {
  inherit: "inheritPermissions",
  "read-only": "access_read_only",
  auto: "permissionDefault",
  "full-access": "access_full",
} as const;
const modeOptions = computed(() => [
  ...(view.value?.modes ?? []).map((preset) => ({
    value: preset.id,
    label: t(modeLabels[preset.id]),
    disabled: !preset.allowed,
  })),
  { value: "custom", label: t("permissionCustom"), disabled: true },
]);
function selectMode(value: string): void {
  const preset = view.value?.modes.find((entry) => entry.id === value);
  if (!preset?.allowed) return;
  mode.value = preset.id;
}
async function perform(action: () => Promise<void>): Promise<void> {
  if (loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    await action();
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}
async function load(): Promise<void> {
  const selected = scope.value;
  const result = await request("/permissions/read", {
    ...selected,
    draft: props.draft,
  });
  if (
    selected.workspace !== props.workspace ||
    selected.thread !== (props.thread ?? null)
  )
    return;
  view.value = result;
  if (props.draft) mode.value = props.selection ?? "inherit";
  else mode.value = result.mode === "custom" ? null : result.mode;
  saved.value = false;
}
async function prepare(): Promise<void> {
  if (props.draft && mode.value !== null) {
    emit("save", mode.value);
    saved.value = true;
    return;
  }
  preview.value = await request("/permissions/preview", {
    ...scope.value,
    values: {},
    mode: mode.value,
  });
  if (preview.value.configuration_revision !== view.value?.revision) {
    throw new Error(t("permissionsChanged"));
  }
  review.value = true;
}
async function apply(): Promise<void> {
  if (!preview.value) return;
  const result = await request("/permissions/apply", {
    ...scope.value,
    values: {},
    mode: mode.value,
    revision: preview.value.revision,
    confirmed: true,
  });
  view.value = result;
  mode.value = result.mode === "custom" ? null : result.mode;
  review.value = false;
  saved.value = true;
}
watch(scope, () => perform(load), { immediate: true });
watch(mode, () => (saved.value = false), { flush: "sync" });
</script>
<template>
  <div class="space-y-4">
    <p class="text-sm text-muted">
      {{
        t(
          thread || draft
            ? "permissionsThread"
            : workspace === "global"
              ? "permissionsGlobal"
              : "permissionsWorkspace",
        )
      }}
    </p>
    <UAlert v-if="error" color="error" variant="soft" :title="error" />
    <UProgress v-if="loading" :aria-label="t('loading')" />
    <UButton v-if="!view && !loading" loading-auto @click="perform(load)">{{
      t("retry")
    }}</UButton>
    <template v-if="view">
      <UAlert
        v-for="warning in view.warnings"
        :key="warning"
        color="warning"
        variant="soft"
        :title="
          warning === 'generalPermissionRestriction'
            ? t('generalPermissionRestriction')
            : warning
        "
      />
      <fieldset :disabled="loading" class="space-y-4">
        <UFormField :label="t('permissionMode')">
          <USelect
            :model-value="mode ?? 'custom'"
            :items="modeOptions"
            class="w-full"
            @update:model-value="selectMode"
          />
        </UFormField>
        <UAlert
          v-if="mode === 'full-access'"
          color="warning"
          variant="soft"
          :title="t('permissionFullMode')"
        />
        <div class="flex flex-wrap gap-2">
          <UButton
            :disabled="mode === null"
            loading-auto
            @click="perform(prepare)"
            >{{ t(saved ? "chatSaved" : "save") }}</UButton
          >
          <UButton
            color="neutral"
            variant="ghost"
            loading-auto
            @click="perform(load)"
            >{{ t("refresh") }}</UButton
          >
        </div>
      </fieldset>
    </template>
    <UModal v-model:open="review" :title="t('preview')" :dismissible="!loading">
      <template #body>
        <UAlert v-if="error" color="error" :title="error" />
        <p class="text-sm mb-3">{{ t("permissionsNextTurn") }}</p>
        <pre class="text-xs whitespace-pre-wrap wrap-anywhere">{{
          preview?.diff || t("permissionsNoChanges")
        }}</pre>
      </template>
      <template #footer
        ><UButton
          :loading="loading"
          :disabled="loading"
          @click="perform(apply)"
          >{{ t("applyPermissions") }}</UButton
        ></template
      >
    </UModal>
  </div>
</template>
