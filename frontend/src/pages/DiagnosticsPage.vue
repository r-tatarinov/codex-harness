<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { request } from "../api";
import { run, state } from "../app";
import { t } from "../i18n";
import type { Finding } from "../types";
import CheckList from "../components/CheckList.vue";

const route = useRoute();
const toast = useToast();
const action = ref<"doctor" | "check">();
const running = ref<"doctor" | "check">();
const input = ref("");
const paths = computed(() =>
  input.value
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean),
);
const findings = ref<Finding[]>();
const checking = computed(() => state.checking || state.busy);
const doctorHint = computed(() =>
  state.draft.global_scope ? t("globalDoctorHint") : t("runDoctorHint"),
);

watch(
  () => route.query.doctor,
  (value) => {
    if (value === "run") action.value = "doctor";
  },
  { immediate: true },
);

function cancel(): void {
  action.value = undefined;
}

async function execute(): Promise<void> {
  if (!action.value || checking.value) return;
  running.value = action.value;
  const doctor = action.value === "doctor";
  cancel();
  await run(async () => {
    if (doctor) {
      state.diagnostics = await request("/diagnostics/run", {
        allow_execution: true,
      });
      [state.hooks, state.policy] = await Promise.all([
        request("/hooks"),
        request("/policy"),
      ]);
    } else {
      findings.value = undefined;
      findings.value = await request("/diagnostics/check", {
        files: paths.value,
        allow_execution: true,
      });
    }
  }, "checking");
  running.value = undefined;
}

async function copy(): Promise<void> {
  if (!state.diagnostics) return;
  const report = state.diagnostics.checks
    .map((check) => check.name + " " + check.status)
    .join("\n");
  try {
    await navigator.clipboard.writeText(report);
    toast.add({ title: t("copied"), icon: "i-lucide-check" });
  } catch {
    toast.add({ title: t("copyFailed"), color: "error" });
  }
}
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-6">
    <section class="space-y-3">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <h2 class="flex items-center gap-2 font-semibold text-highlighted">
          Codex Harness Doctor
          <UBadge v-if="state.diagnostics" variant="subtle" color="neutral">{{
            state.diagnostics.result
          }}</UBadge>
        </h2>
        <div class="flex flex-wrap gap-2">
          <UButton
            v-if="state.diagnostics"
            color="neutral"
            variant="outline"
            icon="i-lucide-copy"
            :label="t('copy')"
            @click="copy"
          />
          <UButton
            icon="i-lucide-stethoscope"
            :label="t('runDoctor')"
            :loading="running === 'doctor'"
            :disabled="checking"
            @click="action = 'doctor'"
          />
        </div>
      </div>
      <p class="text-sm text-muted">{{ doctorHint }}</p>
      <UProgress v-if="checking" :aria-label="t('running')" />
      <template v-if="state.diagnostics">
        <UAlert
          v-if="state.diagnostics.result === 'FAIL'"
          color="error"
          variant="subtle"
          icon="i-lucide-circle-alert"
          :title="t('doctorFail')"
        />
        <UAlert
          v-else-if="state.diagnostics.result === 'UNKNOWN'"
          color="warning"
          variant="subtle"
          icon="i-lucide-info"
          :title="t('trust')"
          :description="t('trustHint')"
        />
        <CheckList :checks="state.diagnostics.checks" />
      </template>
      <p v-else class="text-sm text-muted">{{ t("noReport") }}</p>
    </section>
    <section
      v-if="!state.draft.global_scope"
      class="space-y-4 border-t border-default pt-5"
    >
      <h2 class="font-semibold text-highlighted">{{ t("checkFiles") }}</h2>
      <UFormField :label="t('files')" :description="t('runFilesHint')">
        <UTextarea
          v-model="input"
          class="w-full font-mono"
          :rows="3"
          :disabled="checking"
          @update:model-value="findings = undefined"
        />
      </UFormField>
      <UButton
        color="neutral"
        variant="outline"
        icon="i-lucide-file-search"
        :label="t('checkFiles')"
        :loading="running === 'check'"
        :disabled="!paths.length || checking"
        @click="action = 'check'"
      />
      <div v-if="findings" class="space-y-2 text-sm" role="status">
        <h3 class="font-medium">{{ t("findings") }} ({{ findings.length }})</h3>
        <ul v-if="findings.length" class="divide-y divide-default">
          <li
            v-for="(finding, index) in findings"
            :key="index"
            class="space-y-1 py-3 wrap-anywhere"
          >
            <code class="font-medium"
              >{{ finding.path }}:{{ finding.line }}:{{ finding.column }}</code
            >
            <p>
              <UBadge variant="subtle" color="warning"
                >{{ finding.tool }} {{ finding.code }}</UBadge
              >
              {{ finding.message }}
            </p>
          </li>
        </ul>
        <p v-else class="text-success">{{ t("noFindings") }}</p>
      </div>
    </section>
    <UModal
      :open="!!action"
      :title="action === 'doctor' ? t('runDoctor') : t('checkFiles')"
      :description="action === 'doctor' ? doctorHint : t('runFilesHint')"
      @update:open="cancel"
    >
      <template #body>
        <code
          v-if="state.project.root"
          class="mb-4 block text-sm wrap-anywhere"
          >{{ state.project.root }}</code
        >
        <p>
          {{
            state.draft.global_scope
              ? t("approveGlobalDoctor")
              : t("approveRun")
          }}
        </p>
      </template>
      <template #footer>
        <UButton
          color="neutral"
          variant="outline"
          :label="t('cancel')"
          @click="cancel"
        />
        <UButton
          :label="action === 'doctor' ? t('runDoctor') : t('checkFiles')"
          :disabled="checking"
          @click="execute"
        />
      </template>
    </UModal>
  </div>
</template>
