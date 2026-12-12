<script setup lang="ts">
import { computed } from "vue";
import { reload, state } from "../app";
import { t } from "../i18n";
import type { Message } from "../i18n";
import { canInstall, install } from "../pwa";
import CheckList from "./CheckList.vue";
import ConfigurationSummary from "./ConfigurationSummary.vue";

const steps: Record<string, Message> = {
  preparation: "wPreparation",
  validation: "wValidation",
  dependencies: "wInstall",
  configuration: "wConfigurationWrite",
  instructions: "wInstructions",
  hooks: "wRegistration",
  verification: "wVerify",
  approval: "wApproval",
  diagnostics: "wDoctor",
};
const operation = computed(() => state.operation);
const finished = computed(() => operation.value.status === "completed");
const needsReview = computed(
  () => finished.value && !operation.value.disable && !operation.value.digest,
);

function stepLabel(key: string): string {
  const title = steps[key];
  return title ? t(title) : key;
}

function stepStatus(index: number): string {
  if (finished.value || index < operation.value.steps.length - 1)
    return "completed";
  return operation.value.status;
}
</script>

<template>
  <div class="space-y-5">
    <div role="status">
      <UProgress
        v-if="operation.status === 'running'"
        :aria-label="t('wRunning')"
        :model-value="null"
      />
      <UAlert
        v-else-if="operation.status === 'failed'"
        icon="i-lucide-circle-x"
        color="error"
        variant="soft"
        :title="t('wFailed')"
        :description="operation.error ?? t('requestFailed')"
        class="wrap-anywhere"
      />
      <UAlert
        v-else-if="needsReview"
        icon="i-lucide-shield-alert"
        color="warning"
        variant="subtle"
        :title="t('wRecheck')"
      />
      <UAlert
        v-else-if="finished"
        icon="i-lucide-circle-check"
        color="success"
        variant="subtle"
        :title="operation.disable ? t('wDisabled') : t('wApplied')"
      />
    </div>
    <ol :aria-label="t('wOperations')" class="space-y-2 text-sm">
      <li
        v-for="(step, index) in operation.steps"
        :key="index"
        class="flex items-center gap-2"
      >
        <UIcon
          v-if="stepStatus(index) === 'completed'"
          name="i-lucide-check"
          class="size-4 text-success"
        />
        <UIcon
          v-else-if="stepStatus(index) === 'failed'"
          name="i-lucide-x"
          class="size-4 text-error"
        />
        <UIcon
          v-else
          name="i-lucide-loader-circle"
          class="size-4 motion-safe:animate-spin"
        />
        {{ stepLabel(step) }}
      </li>
    </ol>
    <template v-if="operation.status === 'failed'">
      <p class="text-sm text-muted">
        {{ operation.digest ? t("wDoctorFailed") : t("wPartial") }}
      </p>
      <code v-if="operation.digest" class="text-xs wrap-anywhere">{{
        operation.digest
      }}</code>
      <div class="flex flex-wrap gap-2">
        <UButton
          icon="i-lucide-refresh-cw"
          :label="t('wReload')"
          :loading="state.busy"
          @click="reload"
        />
        <UButton
          :label="t('review')"
          :to="
            operation.global_scope ? '/global' : '/installation?step=preview'
          "
          color="neutral"
          variant="outline"
        />
        <UButton
          :label="t('diagnostics')"
          to="/diagnostics"
          color="neutral"
          variant="ghost"
        />
      </div>
    </template>
    <template v-if="finished">
      <ConfigurationSummary
        v-if="
          !operation.disable &&
          !needsReview &&
          (state.project.configured || operation.global_scope)
        "
        :settings="
          operation.global_scope
            ? state.project.global_draft.settings
            : state.project.draft.settings
        "
        :global-scope="operation.global_scope"
        applied
      />
      <p v-if="operation.digest" class="text-sm text-muted">
        {{ t("wStartTurn") }}
      </p>
      <UAlert
        v-if="!operation.disable && !needsReview"
        color="neutral"
        variant="subtle"
        icon="i-lucide-info"
        :title="t('trust')"
        :description="t('trustHint')"
      />
      <section v-if="operation.report" class="space-y-2">
        <h3 class="font-medium text-highlighted">
          {{ t("diagnostics") }} · {{ operation.report.result }}
        </h3>
        <CheckList :checks="operation.report.checks" />
      </section>
      <div class="flex flex-wrap items-center gap-2">
        <UButton
          v-if="needsReview"
          :label="t('review')"
          to="/installation?step=preview"
        />
        <UButton
          :label="operation.global_scope ? t('projects') : t('dashboard')"
          :to="operation.global_scope ? '/projects' : '/dashboard'"
          :icon="
            operation.global_scope
              ? 'i-lucide-folders'
              : 'i-lucide-layout-dashboard'
          "
          :variant="needsReview ? 'outline' : 'solid'"
        />
        <UButton
          v-if="canInstall"
          :label="t('installApp')"
          icon="i-lucide-download"
          color="neutral"
          variant="outline"
          @click="install"
        />
      </div>
    </template>
  </div>
</template>
