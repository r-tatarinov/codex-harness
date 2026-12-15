<script setup lang="ts">
import { computed, ref, onMounted } from "vue";
import { state, run, dirty, stopPanel } from "../app";
import { request } from "../api";
import { locale, t } from "../i18n";
import {
  canInstall,
  install,
  installed,
  launchCommand,
  offlineReady,
  registrationFailed,
} from "../pwa";
const panelAction = ref<"remove" | "stop" | "activation">();
const launcher = ref<{ installed: boolean; path: string }>();
const activation = ref<{ enabled: boolean }>();
const panelActionTitle = computed(() => {
  if (panelAction.value === "activation") return t("activationLabel");
  if (panelAction.value === "stop") return t("stopPanel");
  return t("removeLauncher");
});
const panelActionBody = computed(() => {
  if (panelAction.value === "activation") return t("activationBody");
  return panelAction.value === "stop" ? t("stopPanelBody") : t("launcherBody");
});
onMounted(async () => {
  await run(async () => {
    launcher.value = await request("/application/launcher", undefined);
    activation.value = await request("/application/startup", undefined);
  });
});

async function confirmPanelAction(): Promise<void> {
  const action = panelAction.value;
  if (!action) return;
  if (action === "activation") {
    const changed = await run(async () => {
      activation.value = await request("/application/startup", {
        enabled: !activation.value?.enabled,
        confirmed: true,
      });
    });
    if (changed) panelAction.value = undefined;
    return;
  }
  const completed =
    action === "stop"
      ? await stopPanel()
      : await run(async () => {
          launcher.value = await request("/application/launcher", {
            action,
            confirmed: true,
          });
        });
  if (completed) panelAction.value = undefined;
}
const languages = [
  { value: "en" as const, label: "English" },
  { value: "ru" as const, label: "Русский" },
];
</script>
<template>
  <section class="space-y-5">
    <div class="grid gap-4 sm:grid-cols-2">
      <UFormField :label="t('theme')">
        <UColorModeSelect :search-input="false" class="w-full" />
      </UFormField>
      <UFormField :label="t('language')">
        <USelect v-model="locale" :items="languages" class="w-full" />
      </UFormField>
    </div>
    <div class="space-y-3 border-t border-default pt-5 text-sm">
      <h2
        class="flex items-center gap-2 text-base font-semibold text-highlighted"
      >
        Codex Harness
        <UBadge color="neutral" variant="subtle"
          >v{{ state.project.version }}</UBadge
        >
      </h2>
      <code class="block text-muted wrap-anywhere">{{
        state.project.executable
      }}</code>
      <div class="flex flex-wrap gap-2">
        <UBadge v-if="installed" icon="i-lucide-check" variant="soft">{{
          t("installed")
        }}</UBadge>
        <UBadge v-if="offlineReady" color="neutral" variant="subtle">{{
          t("swReady")
        }}</UBadge>
        <UBadge v-if="registrationFailed" color="warning" variant="subtle">{{
          t("swUnavailable")
        }}</UBadge>
      </div>
      <p class="max-w-prose text-muted">{{ t("pwaHint") }}</p>
      <code
        v-if="activation && !activation.enabled"
        class="block rounded-md bg-elevated p-3"
        >{{ launchCommand }}</code
      >
      <UButton
        v-if="canInstall"
        icon="i-lucide-download"
        :label="t('installApp')"
        @click="install"
      />
      <section class="space-y-3 border-t border-default pt-4">
        <USwitch
          :model-value="activation?.enabled ?? false"
          :disabled="
            !activation || state.busy || state.operation.status === 'running'
          "
          :label="t('activationLabel')"
          :description="t('activationBody')"
          @update:model-value="panelAction = 'activation'"
        />
        <h3 v-if="launcher?.installed" class="font-semibold">
          {{ t("desktopLauncher") }}
        </h3>
        <p v-if="launcher?.installed" class="max-w-prose text-muted">
          {{ t("launcherBody") }}
        </p>
        <code
          v-if="launcher?.installed"
          class="block text-muted wrap-anywhere"
          >{{ launcher.path }}</code
        >
        <div class="flex flex-wrap gap-2">
          <UButton
            v-if="launcher?.installed"
            icon="i-lucide-monitor"
            :label="t('removeLauncher')"
            :disabled="
              !launcher ||
              state.busy ||
              state.checking ||
              state.operation.status === 'running'
            "
            @click="panelAction = 'remove'"
          />
          <UButton
            icon="i-lucide-power"
            color="neutral"
            variant="outline"
            :label="t('stopPanel')"
            :disabled="
              state.busy ||
              state.checking ||
              state.operation.status === 'running'
            "
            @click="panelAction = 'stop'"
          />
        </div>
      </section>
    </div>
  </section>
  <UModal
    :open="!!panelAction"
    :title="panelActionTitle"
    :description="panelActionBody"
    @update:open="
      (value) => {
        if (!value) panelAction = undefined;
      }
    "
  >
    <template v-if="panelAction === 'stop' && dirty" #body>
      <UAlert
        color="warning"
        variant="subtle"
        :title="t('unsaved')"
        :description="t('stopPanelUnsaved')"
      />
    </template>
    <template #footer>
      <UButton
        :label="t('cancel')"
        color="neutral"
        variant="outline"
        :disabled="state.busy"
        @click="panelAction = undefined"
      />
      <UButton
        :label="panelActionTitle"
        :loading="state.busy"
        @click="confirmPanelAction"
      />
    </template>
  </UModal>
</template>
