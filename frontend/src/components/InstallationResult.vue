<script setup lang="ts">
import { computed } from "vue";
import { reload, state } from "../app";
import { t } from "../i18n";
import type { Message } from "../i18n";
import { canInstall, install } from "../pwa";

const steps: Record<string, Message> = {
  preparation: "wPreparation",
  validation: "wValidation",
  dependencies: "wInstall",
  configuration: "wConfigurationWrite",
  hooks: "wRegistration",
  verification: "wVerify",
  approval: "wApproval",
  diagnostics: "wDoctor",
};
const operation = computed(() => state.operation);
const finished = computed(() => operation.value.status === "completed");
function stepLabel(key: string): string {
  const title = steps[key];
  return title ? t(title) : key;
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
    </div>

    <p v-if="operation.status === 'running'" class="text-sm">
      {{ stepLabel(operation.steps.at(-1) ?? "preparation") }}
    </p>
    <div v-if="operation.status === 'failed'" class="flex flex-wrap gap-2">
      <UButton loading-auto :label="t('wReload')" @click="reload" /><UButton
        to="/diagnostics"
        variant="outline"
        :label="t('diagnostics')"
      />
    </div>
    <details v-if="finished" class="space-y-2">
      <summary class="cursor-pointer font-medium text-success">
        {{ operation.disable ? t("wDisabled") : t("wApplied") }} ·
        {{ t("wDetails") }}
      </summary>
      <p v-if="operation.digest" class="text-sm">
        {{ t("wStartTurn") }} {{ t("trustHint") }}
      </p>
      <div class="flex gap-2 flex-wrap">
        <UButton
          to="/dashboard"
          :label="t('dashboard')"
          variant="outline"
        /><UButton
          to="/diagnostics?doctor=run"
          :label="t('runDoctor')"
          variant="outline"
        /><UButton
          v-if="canInstall"
          :label="t('installApp')"
          @click="install"
        />
      </div>
    </details>
  </div>
</template>
