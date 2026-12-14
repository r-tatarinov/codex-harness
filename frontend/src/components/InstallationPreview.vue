<script setup lang="ts">
import { computed, ref } from "vue";
import { applyChanges, previewChanges, state } from "../app";
import { t } from "../i18n";
import type { Message } from "../i18n";
import type { Preview } from "../types";
import ConfigurationSummary from "./ConfigurationSummary.vue";

const { plan } = defineProps<{ plan: Preview }>();
defineEmits<{ back: [] }>();
const allowExecution = ref(false);
const confirmPython = ref(false);
const confirmGlobal = ref(false);

const messages: Record<string, Message> = {
  stack_mismatch: "wMismatchWarning",
  missing_dependencies: "wBlockDependencies",
  missing_shared_tools: "wBlockShared",
  no_local_hooks: "wNoLocalHooks",
  missing_node: "wBlockNode",
  missing_manager: "wManagerMissing",
  missing_nuxt: "wBlockNuxt",
};

function message(code: string): string {
  const key = messages[code];
  return key ? t(key) : code;
}

const confirmed = computed(
  () =>
    !plan.blockers.length &&
    (!state.draft.global_scope || confirmGlobal.value) &&
    (!plan.requires_execution || allowExecution.value) &&
    (!plan.changes_python || confirmPython.value),
);
const action = computed(() => {
  if (state.draft.disable) return t("disable");
  if (plan.digest) return t("wApprove");
  return t("apply");
});

function lineStyle(line: string): string {
  if (line.startsWith("+")) return "bg-success/10 text-success";
  if (line.startsWith("-")) return "bg-error/10 text-error";
  if (line.startsWith("@@")) return "text-info";
  return "";
}

async function apply(): Promise<void> {
  if (confirmed.value)
    await applyChanges(
      allowExecution.value,
      confirmPython.value,
      confirmGlobal.value,
    );
}
</script>

<template>
  <div class="space-y-5">
    <template v-if="state.draft.disable">
      <UAlert
        icon="i-lucide-shield-off"
        color="warning"
        variant="subtle"
        :title="t('disable')"
        :description="t('wDisableHint')"
      />
      <code class="text-sm wrap-anywhere">{{ state.project.root }}</code>
    </template>
    <template v-else>
      <p class="text-sm text-muted">
        {{ state.draft.global_scope ? t("globalPreview") : t("wPreviewHint") }}
      </p>
      <ConfigurationSummary
        :settings="state.draft.settings"
        :global-scope="state.draft.global_scope"
      />
    </template>
    <div v-if="plan.packages.length" class="space-y-2">
      <h3 class="font-medium text-highlighted">
        {{
          state.draft.install_deps
            ? t("wPlannedPackages")
            : t("wMissingDependencies")
        }}
        <span v-if="plan.package_manager"> · {{ plan.package_manager }}</span>
      </h3>
      <p class="font-mono text-sm wrap-anywhere">
        {{ plan.packages.join(", ") }}
      </p>
      <p v-if="state.draft.install_deps" class="text-sm text-muted">
        {{
          state.draft.global_scope
            ? t("wSharedPermission")
            : t("wInstallPermission")
        }}
      </p>
      <UButton
        v-else
        to="/installation?step=dependencies"
        icon="i-lucide-package-check"
        color="neutral"
        variant="outline"
        :label="t('dependencies')"
      />
    </div>
    <UAlert
      v-for="blocker in plan.blockers"
      :key="blocker"
      color="error"
      variant="subtle"
      icon="i-lucide-circle-alert"
      :title="message(blocker)"
    />
    <UAlert
      v-for="warning in plan.warnings"
      :key="warning"
      icon="i-lucide-triangle-alert"
      color="warning"
      variant="subtle"
      :title="message(warning)"
      class="wrap-anywhere"
    />
    <section class="space-y-2">
      <h3 class="font-medium text-highlighted">{{ t("wChanges") }}</h3>
      <div
        v-if="plan.package_files.length"
        class="space-y-2 text-sm text-muted"
      >
        <p>
          {{ state.draft.global_scope ? t("wSharedHelp") : t("wManagedFiles") }}
        </p>
        <ul class="space-y-1">
          <li
            v-for="file in plan.package_files"
            :key="file"
            class="font-mono text-xs wrap-anywhere"
          >
            {{ file }}
          </li>
        </ul>
      </div>
      <p
        v-if="!plan.package_files.length && !Object.keys(plan.diffs).length"
        class="text-sm text-muted"
      >
        {{ t("wNoChanges") }}
      </p>
      <UCollapsible
        v-for="(diff, path, index) in plan.diffs"
        :key="path"
        class="min-w-0"
        :default-open="index === 0"
      >
        <template #default="{ open }">
          <UButton
            :icon="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'"
            :label="path"
            color="neutral"
            variant="soft"
            class="w-full text-start font-mono text-xs"
            :ui="{ label: 'whitespace-normal wrap-anywhere' }"
          />
        </template>
        <template #content>
          <pre
            tabindex="0"
            class="max-h-72 overflow-auto rounded-b-md bg-muted py-2 font-mono text-xs leading-5"
          ><code v-for="(line, number) in diff.split('\n')" :key="number" class="block min-h-5 px-3 wrap-anywhere whitespace-pre-wrap" :class="lineStyle(line)">{{ line }}</code></pre>
        </template>
      </UCollapsible>
    </section>
    <div v-if="plan.digest" class="space-y-2 text-sm">
      <h3 class="font-medium">{{ t("digest") }}</h3>
      <code class="text-xs wrap-anywhere">{{ plan.digest }}</code>
      <p class="text-muted">{{ t("policyHint") }}</p>
    </div>
    <p
      v-else-if="!state.draft.disable && !plan.blockers.length"
      class="text-sm text-warning"
    >
      {{ t("wNeedsReview") }}
    </p>
    <UCheckbox
      v-if="state.draft.global_scope"
      :model-value="confirmGlobal"
      name="confirm_global"
      :label="t('globalConsent')"
      :description="t('globalExecution')"
      @update:model-value="confirmGlobal = $event === true"
    />
    <UCheckbox
      v-if="plan.requires_execution && !plan.blockers.length"
      :model-value="allowExecution"
      name="allow_execution"
      :label="t('wConfirmTools')"
      :description="t('wEnableWarning')"
      @update:model-value="allowExecution = $event === true"
    />
    <UCheckbox
      v-if="plan.changes_python && !plan.blockers.length"
      :model-value="confirmPython"
      name="confirm_python"
      :label="t('wConfirmPython')"
      :description="t('globalWarning')"
      @update:model-value="confirmPython = $event === true"
    />
    <div
      class="flex flex-wrap items-center justify-between gap-2 border-t border-default pt-4"
    >
      <UButton
        :label="t('back')"
        color="neutral"
        variant="outline"
        icon="i-lucide-arrow-left"
        :disabled="state.busy"
        @click="$emit('back')"
      />
      <UButton
        v-if="plan.blockers.length"
        icon="i-lucide-rotate-cw"
        color="neutral"
        variant="outline"
        :label="t('refresh')"
        @click="previewChanges"
      />
      <UButton
        :label="action"
        :icon="state.draft.disable ? 'i-lucide-shield-off' : 'i-lucide-check'"
        :color="state.draft.disable ? 'error' : 'primary'"
        :disabled="!confirmed"
        :loading="state.busy"
        :ui="{ label: 'whitespace-normal text-start' }"
        @click="apply"
      />
    </div>
  </div>
</template>
