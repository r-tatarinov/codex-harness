<script setup lang="ts">
import { computed } from "vue";
import { connection } from "../api";
import { connect, problem, resuming } from "../app";
import { t } from "../i18n";
import { launchCommand } from "../pwa";

const failure = computed(() => {
  switch (connection.value) {
    case "stopped":
      return { title: t("panelStopped"), body: t("panelStoppedBody") };
    case "offline":
      return { title: t("offline"), body: t("offlineBody") };
    case "login":
      return { title: t("login"), body: t("loginBody") };
    case "changed":
      return { title: t("changed"), body: t("changedBody") };
    default:
      return { title: t("requestFailed"), body: problem.value };
  }
});

function retry(): void {
  if (connection.value === "stopped") connection.value = "connecting";
  if (connection.value === "changed") {
    history.replaceState(null, "", location.hash.split("?")[0]);
    location.reload();
  } else
    connect().catch((error: unknown) => {
      problem.value = String(error);
    });
}
</script>

<template>
  <main class="grid min-h-dvh place-content-center p-6">
    <section class="w-full max-w-md space-y-4">
      <h1
        class="flex items-center gap-3 text-xl font-semibold text-highlighted"
      >
        <img src="/harness.svg" alt="" width="34" height="34" />Codex Harness
      </h1>
      <div
        v-if="connection === 'connecting' && resuming"
        role="status"
        class="space-y-2"
      >
        <p>{{ t("installation") }} · {{ t("wRunning") }}</p>
        <UProgress :aria-label="t('wRunning')" />
      </div>
      <div v-else-if="connection === 'connecting'" class="space-y-3">
        <USkeleton class="h-5 w-56" />
        <USkeleton class="h-4 w-44" />
        <span class="sr-only">{{ t("loading") }}</span>
      </div>
      <template v-else>
        <UAlert
          icon="i-lucide-unplug"
          variant="subtle"
          color="warning"
          :title="failure.title"
          :description="failure.body"
          class="wrap-anywhere"
        />
        <code
          v-if="connection === 'offline'"
          class="block rounded-md bg-elevated px-3 py-2 text-sm"
          >{{ launchCommand }}</code
        >
        <template v-if="connection === 'error'">
          <p class="text-sm text-muted">{{ t("configRecovery") }}</p>
          <code class="block rounded-md bg-elevated px-3 py-2 text-sm"
            >codex-harness doctor</code
          >
        </template>
        <UButton
          icon="i-lucide-refresh-cw"
          :label="connection === 'changed' ? t('refresh') : t('retry')"
          @click="retry"
        />
      </template>
    </section>
  </main>
</template>
