<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import {
  applyChanges,
  dirty,
  discardPrompt,
  previewChanges,
  state,
} from "../app";
import InstallationPreview from "./InstallationPreview.vue";
import InstallationResult from "./InstallationResult.vue";
import { t } from "../i18n";

const route = useRoute();
const router = useRouter();
type Action = "verify" | "packages" | "disable" | "preview";
const action = ref<Action>();
const disableOpen = ref(false);
const pending = computed(() => !!state.operation.pending_draft && !dirty.value);
const running = computed(() => state.operation.status === "running");
const locked = computed(() => state.busy || running.value);
const globalScope = computed(() => state.draft.global_scope);
const canDisable = computed(
  () =>
    state.project.configured &&
    !state.project.global_enabled &&
    !globalScope.value,
);
const preview = computed(() => state.preview);

const confirmLabel = computed(() => {
  if (action.value === "preview") return t("preview");
  if (action.value === "packages") return t("installPackages");
  if (action.value === "disable") return t("disable");
  return preview.value?.requires_execution ? t("verifyApply") : t("wApprove");
});
async function cancel(): Promise<void> {
  if (dirty.value || pending.value) {
    discardPrompt.value = "cancel";
    return;
  }
  await router.replace("/dashboard");
}
async function save(): Promise<void> {
  if (!preview.value && !(await previewChanges())) return;
  await applyChanges("save");
}
async function review(next: Action): Promise<void> {
  disableOpen.value = false;
  const special = next === "disable" || next === "packages";
  const ready = !special && preview.value;
  if (ready || (await previewChanges(special ? next : undefined)))
    action.value = next;
}
function close(): void {
  if (action.value === "disable" || action.value === "packages")
    state.preview = null;
  action.value = undefined;
}
async function confirm(): Promise<void> {
  if (!action.value || action.value === "preview") return;
  await applyChanges(action.value);
  close();
}
watch(
  () => route.query.tab,
  async (tab) => {
    if (tab !== "disable" && tab !== "preview") return;
    await router.replace({ query: {} });
    if (tab === "disable") disableOpen.value = canDisable.value;
    else await review("preview");
  },
  { immediate: true },
);
onBeforeRouteLeave(() => {
  if (!running.value) close();
});
defineExpose({ review });
</script>
<template>
  <div
    class="sticky -bottom-4 sm:-bottom-6 z-10 max-h-[50dvh] overflow-y-auto border-t border-default bg-default py-3 space-y-2"
  >
    <InstallationResult v-if="state.operation.status !== 'idle'" />
    <p v-if="state.error" role="alert" class="text-error wrap-anywhere">
      {{ state.error }}
    </p>
    <div v-if="!running" class="flex flex-wrap gap-2 items-center justify-end">
      <div
        v-if="pending || globalScope || dirty"
        class="grow basis-full sm:basis-52 text-xs text-muted"
      >
        <template v-if="pending"
          ><strong class="text-warning">{{ t("pendingChecks") }}</strong
          ><br />{{ t("pendingInfo") }}</template
        >
        <template v-else-if="globalScope">{{ t("globalConsent") }}</template>
        <template v-else-if="dirty">{{ t("unsaved") }}</template>
      </div>
      <UButton
        v-if="canDisable"
        :disabled="locked"
        color="error"
        variant="ghost"
        :label="t('disable')"
        @click="disableOpen = true"
      />
      <UButton
        :label="t('cancel')"
        color="neutral"
        variant="ghost"
        :disabled="locked"
        @click="cancel"
      />
      <UButton
        :label="t('preview')"
        :disabled="locked"
        variant="outline"
        color="neutral"
        loading-auto
        @click="review('preview')"
      />
      <UButton
        v-if="pending"
        :label="t('verifyApply')"
        :disabled="locked"
        loading-auto
        icon="i-lucide-shield-check"
        @click="review('verify')"
      />
      <UButton
        v-if="!pending"
        :label="t('save')"
        :disabled="locked"
        loading-auto
        icon="i-lucide-check"
        @click="save"
      />
    </div>
  </div>
  <UModal
    v-model:open="disableOpen"
    :title="t('disable')"
    :description="t('wDisableHint')"
  >
    <template #body
      ><code>{{ state.project.root }}</code>
      <p v-if="dirty || pending">{{ t("wDisableDraft") }}</p></template
    >
    <template #footer
      ><UButton
        :label="t('cancel')"
        variant="outline"
        color="neutral"
        @click="disableOpen = false" /><UButton
        :label="t('preview')"
        @click="review('disable')"
    /></template>
  </UModal>
  <UModal
    :open="!!action"
    :ui="{ content: 'sm:max-w-3xl' }"
    :title="confirmLabel"
    :dismissible="!locked"
    @update:open="close"
  >
    <template #body>
      <InstallationPreview
        v-if="preview"
        :plan="preview"
        :disable="action === 'disable'"
      />
      <p
        v-if="action === 'verify' && preview?.requires_execution"
        class="mt-3 text-warning"
      >
        {{ t("wEnableWarning") }}
      </p>
      <p v-if="globalScope && action === 'verify'" class="mt-3">
        {{ t("globalExecution") }}
      </p>
      <p v-if="preview?.changes_python && action === 'verify'" class="mt-3">
        {{ t("globalWarning") }}
      </p>
    </template>
    <template v-if="action !== 'preview'" #footer
      ><UButton
        :label="t('cancel')"
        color="neutral"
        variant="outline"
        :disabled="locked"
        @click="close" /><UButton
        :disabled="!preview || !!preview.blockers.length || locked"
        loading-auto
        :color="action === 'disable' ? 'error' : 'primary'"
        :label="confirmLabel"
        @click="confirm"
    /></template>
  </UModal>
</template>
