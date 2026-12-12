<script setup lang="ts">
import { useEventListener } from "@vueuse/core";
import { computed, reactive, ref } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { inheritedSettings, sharedPython, state } from "../app";
import { t } from "../i18n";
import { severityOf, summaryValue } from "../ruleValues";
import { stackNames } from "../selection";
import type { Json, Rule } from "../types";

const { rule } = defineProps<{ rule: Rule }>();
const emit = defineEmits<{ close: []; save: [value: Json]; customize: [] }>();
const values = Array.isArray(rule.value) ? rule.value : [];
const form = reactive({
  severity: severityOf(rule.value),
  options: JSON.stringify(values.slice(1), null, 2),
  limit: typeof rule.value === "number" ? rule.value : null,
  enabled: rule.value === true,
  choice: typeof rule.value === "string" ? rule.value : "",
  list:
    typeof rule.value === "string"
      ? [rule.value]
      : values.filter((value) => typeof value === "string"),
});
const initial = JSON.stringify(form);
const changed = computed(() => JSON.stringify(form) !== initial);
const canSave = computed(() => {
  if (rule.kind === "number" && form.limit === null) return false;
  if (rule.kind === "choice" && !form.choice) return false;
  return changed.value || rule.value === null;
});
const needsCustom = computed(
  () => rule.kind === "eslint" && state.draft.settings.profile !== "custom",
);
const severities = computed(() => [
  { label: t("wOff"), value: 0, disabled: rule.mandatory },
  { label: t("wWarning"), value: 1, disabled: rule.mandatory },
  { label: t("wError"), value: 2 },
]);
const error = ref("");

function restore(): void {
  if (rule.scope === "python" || rule.section === "options") {
    emit("save", rule.default);
    return;
  }
  emit("save", inheritedSettings.value?.[rule.section][rule.key] ?? null);
}

function isOptionList(value: unknown): value is Json[] {
  return (
    Array.isArray(value) && value.every((option: unknown) => option !== null)
  );
}

function optionsJson(): Json[] {
  const parsed: unknown = JSON.parse(form.options);
  if (!isOptionList(parsed)) throw new TypeError(t("wJsonArray"));
  return parsed;
}

function readValue(): Json {
  switch (rule.kind) {
    case "number":
      return form.limit;
    case "switch":
      return form.enabled;
    case "list":
      return [...form.list];
    case "choice":
      return form.choice;
    case "eslint":
      return [form.severity, ...optionsJson()];
    case "readonly":
      return rule.value;
  }
}

function save(): void {
  if (!canSave.value) return;
  try {
    emit("save", readValue());
  } catch (reason) {
    error.value =
      reason instanceof TypeError ? reason.message : t("wInvalidJson");
  }
}

function confirmClose(): boolean {
  return !changed.value || window.confirm(t("discardAsk"));
}

function close(): void {
  if (!state.busy && confirmClose()) emit("close");
}

onBeforeRouteLeave(confirmClose);
useEventListener(window, "beforeunload", (event) => {
  if (changed.value) event.preventDefault();
});
</script>

<template>
  <USlideover
    open
    :title="rule.code"
    :description="rule.analyzer + ' · ' + stackNames(rule.languages)"
    :ui="{
      title: 'font-mono text-sm wrap-anywhere',
      header: 'min-w-0',
      footer: 'flex-wrap',
    }"
    @update:open="close"
  >
    <template #body>
      <div
        class="space-y-5"
        spellcheck="false"
        autocapitalize="off"
        autocorrect="off"
      >
        <UAlert
          v-if="rule.scope === 'python' && sharedPython"
          icon="i-lucide-globe"
          color="warning"
          variant="soft"
          :title="t('globalWarning')"
        />
        <p v-if="rule.description" class="text-sm text-muted wrap-anywhere">
          {{ rule.description }}
        </p>
        <dl class="space-y-3 text-sm">
          <div v-for="field in ['default', 'value'] as const" :key="field">
            <dt class="text-muted">
              {{ field === "default" ? t("wDefault") : t("wCurrent") }}
            </dt>
            <dd class="mt-1 font-mono text-sm text-highlighted wrap-anywhere">
              {{ summaryValue(rule, rule[field]) }}
            </dd>
          </div>
        </dl>
        <USeparator />
        <UBadge
          v-if="rule.kind === 'readonly'"
          color="neutral"
          variant="subtle"
        >
          {{ t("wReadOnly") }}
        </UBadge>
        <div v-else-if="needsCustom" class="space-y-3">
          <p class="text-sm">{{ t("wNeedsCustom") }}</p>
          <UButton
            :label="t('wSwitchProfile')"
            :loading="state.busy"
            @click="emit('customize')"
          />
        </div>
        <UForm
          v-else
          id="rule-editor"
          :state="form"
          class="space-y-4"
          :aria-label="rule.code"
          @submit="save"
        >
          <UFormField
            v-if="rule.kind === 'number'"
            :label="rule.code"
            name="limit"
            class="wrap-anywhere"
          >
            <UInputNumber v-model="form.limit" :min="1" :step="1" required />
          </UFormField>
          <USwitch
            v-else-if="rule.kind === 'switch'"
            v-model="form.enabled"
            :label="rule.code"
            :description="rule.inherits_when_off ? t('wInheritOff') : ''"
            name="enabled"
          />
          <UFormField
            v-else-if="rule.kind === 'choice'"
            :label="rule.code"
            name="choice"
          >
            <USelectMenu
              v-model="form.choice"
              :items="rule.choices"
              class="w-full"
              required
            />
          </UFormField>
          <UFormField
            v-else-if="rule.kind === 'list'"
            :label="rule.code"
            name="list"
            :help="rule.choices.length ? '' : t('wListHelp')"
          >
            <USelectMenu
              v-if="rule.choices.length"
              v-model="form.list"
              multiple
              :items="rule.choices"
              class="w-full"
            />
            <UInputTags
              v-else
              v-model="form.list"
              class="w-full"
              add-on-blur
              add-on-paste
            />
          </UFormField>
          <template v-else>
            <UFormField
              :label="t('wSeverity')"
              name="severity"
              :help="rule.mandatory ? t('wMandatory') : ''"
            >
              <USelect
                v-model="form.severity"
                :items="severities"
                :disabled="rule.mandatory"
                class="w-full"
              />
            </UFormField>
            <UFormField
              :label="t('wJson')"
              name="options"
              :help="t('wJsonArray')"
              :error="error || false"
            >
              <UTextarea
                v-model="form.options"
                :rows="6"
                class="w-full"
                :ui="{ base: 'font-mono' }"
                @update:model-value="error = ''"
              />
            </UFormField>
          </template>
        </UForm>
        <UButton
          v-if="rule.modified && rule.kind !== 'readonly' && !needsCustom"
          icon="i-lucide-rotate-ccw"
          color="neutral"
          variant="outline"
          :label="t('wResetValue')"
          :disabled="state.busy"
          @click="restore"
        />
        <UAlert
          v-if="state.error"
          :title="state.error"
          color="error"
          variant="soft"
          class="wrap-anywhere"
        />
      </div>
    </template>
    <template #footer>
      <UButton
        color="neutral"
        variant="outline"
        :label="t('cancel')"
        :disabled="state.busy"
        @click="close"
      />
      <UButton
        v-if="rule.kind !== 'readonly' && !needsCustom"
        form="rule-editor"
        type="submit"
        :label="t('wSaveDraft')"
        :loading="state.busy"
        :disabled="!canSave"
      />
    </template>
  </USlideover>
</template>
