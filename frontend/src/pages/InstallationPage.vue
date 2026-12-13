<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import {
  dirty,
  discardChanges,
  discardPrompt,
  previewChanges,
  reload,
  state,
} from "../app";
import AnalyzerSelection from "../components/AnalyzerSelection.vue";
import DependencyOptions from "../components/DependencyOptions.vue";
import EnvironmentInfo from "../components/EnvironmentInfo.vue";
import InstallationPreview from "../components/InstallationPreview.vue";
import InstallationResult from "../components/InstallationResult.vue";
import ProfileChoice from "../components/ProfileChoice.vue";
import ProjectStack from "../components/ProjectStack.vue";
import { t } from "../i18n";

const route = useRoute();
const router = useRouter();
const wizard = useTemplateRef<HTMLDivElement>("wizard");
const title = useTemplateRef<HTMLHeadingElement>("title");
const disableOpen = ref(false);
const steps = computed(() =>
  [
    { value: "environment", title: t("wEnvironment") },
    { value: "stack", title: t("wStack"), projectOnly: true },
    { value: "profile", title: t("profile") },
    { value: "analyzers", title: t("analyzers") },
    { value: "dependencies", title: t("dependencies"), projectOnly: true },
    { value: "preview", title: t("preview") },
    { value: "installation", title: t("installation") },
    { value: "completion", title: t("wCompletion") },
  ].filter((item) => !item.projectOnly || !state.draft.global_scope),
);
const phase = computed(() => state.operation.status);
const step = computed(() => {
  if (phase.value === "running") return "installation";
  const request = route.query.step;
  if (request === "installation" || request === "completion") {
    if (phase.value === "completed") return "completion";
    if (phase.value === "failed") return "installation";
    return "environment";
  }
  return (
    steps.value.find((item) => item.value === request)?.value ?? "environment"
  );
});
const index = computed(() =>
  steps.value.findIndex(({ value }) => step.value === value),
);
const current = computed(() => steps.value[index.value]);
const next = computed(() => steps.value[index.value + 1]?.value);
const inProgress = computed(() => phase.value === "running" || state.busy);
const choices = computed(() =>
  steps.value.map((item) => ({
    ...item,
    label: item.title,
    disabled: inProgress.value || !validFor(item.value),
  })),
);

function validFor(target: string): boolean {
  const { settings } = state.draft;
  if (target === "installation" || target === "completion") return false;
  if (target === "environment" || target === "stack") return true;
  if (!settings.languages.length) return false;
  return (
    target === "profile" ||
    target === "analyzers" ||
    !!settings.analyzers.length
  );
}

async function go(value?: string | number): Promise<void> {
  if (!value || inProgress.value) return;
  await router.replace({ path: "/installation", query: { step: value } });
}

async function back(): Promise<void> {
  await go(
    state.draft.disable ? "environment" : steps.value[index.value - 1]?.value,
  );
}

async function cancel(): Promise<void> {
  if (dirty.value) {
    discardPrompt.value = "cancel";
    return;
  }
  if (await discardChanges()) await router.replace("/dashboard");
}

async function disable(): Promise<void> {
  disableOpen.value = false;
  if (!(await discardChanges())) return;
  state.draft.disable = true;
  await go("preview");
}

function clearDisable(): void {
  if (state.draft.disable && phase.value !== "running")
    state.draft.disable = false;
}

watch(
  () => route.query.step,
  (value) => {
    disableOpen.value =
      value === "disable" &&
      state.project.configured &&
      !state.project.global_enabled;
  },
  { immediate: true },
);

watch(
  step,
  async (value, previous) => {
    if (value === "preview") await previewChanges();
    else if (value !== "installation") clearDisable();
    if (previous) {
      await nextTick();
      title.value?.focus({ preventScroll: true });
      wizard.value?.scrollIntoView({ block: "start" });
    }
  },
  { immediate: true },
);

onBeforeRouteLeave(clearDisable);
</script>

<template>
  <div ref="wizard" class="@container mx-auto w-full max-w-5xl scroll-mt-4">
    <div
      class="grid min-w-0 items-start gap-5 @3xl:grid-cols-[13rem_minmax(0,1fr)] @3xl:gap-8"
    >
      <nav
        :aria-label="t('installation')"
        class="hidden @3xl:sticky @3xl:top-0 @3xl:block"
      >
        <UStepper
          :model-value="step"
          :items="choices"
          :linear="false"
          orientation="vertical"
          :ui="{
            header: 'w-full',
            title: 'group-data-[state=active]:text-highlighted',
            trigger:
              'group-data-[state=completed]:bg-elevated group-data-[state=completed]:text-default after:absolute after:inset-y-0 after:start-0 after:w-52',
          }"
          @update:model-value="go"
        />
      </nav>
      <div class="min-w-0 space-y-5">
        <div class="space-y-2 @3xl:hidden">
          <div class="flex items-center justify-between gap-2">
            <span class="text-sm text-muted"
              >{{ t("wStep") }} {{ index + 1 }} / {{ steps.length }}</span
            >
            <USelect
              :model-value="step"
              :items="choices"
              :aria-label="t('wStep')"
              :disabled="inProgress"
              @update:model-value="go"
            />
          </div>
          <UProgress
            :aria-label="t('wStep')"
            size="xs"
            :max="steps.length"
            :model-value="index + 1"
          />
        </div>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2
            ref="title"
            tabindex="-1"
            class="scroll-mt-4 text-xl font-semibold text-highlighted"
          >
            {{ current?.title }}
          </h2>
          <UButton
            v-if="step !== 'installation' && step !== 'completion'"
            :label="t('cancel')"
            color="neutral"
            variant="ghost"
            :disabled="inProgress"
            @click="cancel"
          />
        </div>
        <EnvironmentInfo v-if="step === 'environment'" />
        <ProjectStack v-else-if="step === 'stack'" />
        <ProfileChoice v-else-if="step === 'profile'" wizard />
        <div v-else-if="step === 'analyzers'" class="space-y-4">
          <p class="text-sm text-muted">
            {{ state.draft.global_scope ? t("globalTools") : t("wToolChoice") }}
          </p>
          <AnalyzerSelection />
        </div>
        <DependencyOptions v-else-if="step === 'dependencies'" />
        <template v-else-if="step === 'preview'">
          <InstallationPreview
            v-if="state.preview"
            :key="state.preview.id"
            :plan="state.preview"
            @back="back"
          />
          <USkeleton v-else-if="state.busy" class="h-52" />
          <div v-else class="flex flex-wrap gap-2">
            <UButton
              :label="t('back')"
              color="neutral"
              variant="outline"
              icon="i-lucide-arrow-left"
              @click="back"
            />
            <UButton
              :label="t('refresh')"
              icon="i-lucide-rotate-cw"
              @click="previewChanges"
            />
            <UButton
              :label="t('wReload')"
              color="neutral"
              variant="ghost"
              @click="reload"
            />
          </div>
        </template>
        <InstallationResult v-else />
        <div
          v-if="next && next !== 'installation' && next !== 'completion'"
          class="flex flex-wrap items-center justify-between gap-2 border-t border-default pt-4"
        >
          <UButton
            v-if="index > 0"
            :label="t('back')"
            icon="i-lucide-arrow-left"
            color="neutral"
            variant="outline"
            :disabled="inProgress"
            @click="back"
          />
          <UButton
            v-else-if="
              state.project.configured && !state.project.global_enabled
            "
            :label="t('disable')"
            color="error"
            variant="ghost"
            icon="i-lucide-shield-off"
            :ui="{ label: 'whitespace-normal text-start' }"
            :disabled="inProgress"
            @click="disableOpen = true"
          />
          <UButton
            class="ms-auto"
            :label="next === 'preview' ? t('review') : t('next')"
            trailing-icon="i-lucide-arrow-right"
            :disabled="!validFor(next) || inProgress"
            @click="go(next)"
          />
        </div>
      </div>
    </div>
    <UModal
      v-model:open="disableOpen"
      :title="t('disable')"
      :description="t('wDisableHint')"
    >
      <template #body>
        <code class="text-sm wrap-anywhere">{{ state.project.root }}</code>
        <p v-if="dirty" class="mt-3 text-sm text-warning">
          {{ t("wDisableDraft") }}
        </p>
      </template>
      <template #footer>
        <UButton
          :label="t('cancel')"
          color="neutral"
          variant="outline"
          @click="disableOpen = false"
        />
        <UButton :label="t('preview')" @click="disable" />
      </template>
    </UModal>
  </div>
</template>
