<script setup lang="ts">
import { request } from "../api";
import { reviewPath, run, state } from "../app";
import { t } from "../i18n";
import HookBadge from "../components/HookBadge.vue";

function purpose(event: string): string {
  switch (event) {
    case "UserPromptSubmit":
    case "PreToolUse":
    case "PostToolUse":
    case "Stop":
      return t(event);
    default:
      return event;
  }
}

function status(event: string): string {
  return (
    state.diagnostics?.checks.find((check) => check.name === event)?.status ??
    "UNKNOWN"
  );
}

async function refresh(): Promise<void> {
  await run(async () => {
    state.hooks = await request("/hooks");
  });
}
</script>

<template>
  <div class="mx-auto w-full max-w-5xl space-y-5">
    <UAlert
      icon="i-lucide-shield-question-mark"
      color="neutral"
      variant="subtle"
      :title="t('trust')"
      :description="t('trustHint')"
    />
    <div class="flex flex-wrap gap-2">
      <UButton
        icon="i-lucide-git-compare"
        :label="t('hookRepair')"
        :to="reviewPath"
      />
      <UButton
        color="neutral"
        variant="outline"
        icon="i-lucide-stethoscope"
        :label="t('runDoctor')"
        to="/diagnostics?doctor=run"
      />
      <UButton
        color="neutral"
        variant="ghost"
        icon="i-lucide-refresh-cw"
        :label="t('refresh')"
        :loading="state.busy"
        @click="refresh"
      />
    </div>
    <ul class="divide-y divide-default border-t border-default text-sm">
      <li v-for="hook in state.hooks" :key="hook.event" class="space-y-3 py-5">
        <h2 class="flex flex-wrap items-center gap-2">
          <code class="font-semibold text-highlighted">{{ hook.event }}</code>
          <HookBadge :hook="hook" />
          <code
            v-for="source in hook.sources"
            :key="source"
            class="text-xs text-muted wrap-anywhere"
            >{{ source }}</code
          >
        </h2>
        <p>{{ purpose(hook.event) }}</p>
        <dl class="grid gap-2 sm:grid-cols-[13rem_1fr]">
          <dt class="text-muted">{{ t("configuredCommand") }}</dt>
          <dd class="min-w-0">
            <code v-if="hook.command" class="wrap-anywhere">{{
              hook.command
            }}</code><span v-else>{{ t("noCommand") }}</span>
          </dd>
          <template v-if="hook.expected_command !== hook.command">
            <dt class="text-muted">{{ t("expectedCommand") }}</dt>
            <dd class="min-w-0">
              <code class="wrap-anywhere">{{ hook.expected_command }}</code>
            </dd>
          </template>
          <dt class="text-muted">{{ t("timeout") }}</dt>
          <dd>
            {{ hook.timeout ?? "—" }}
            <span
              v-if="hook.timeout !== hook.expected_timeout"
              class="text-muted"
              >({{ t("expectedTimeout") }} {{ hook.expected_timeout }}
              {{ t("seconds") }})</span
            >
          </dd>
          <dt class="text-muted">{{ t("isolated") }}</dt>
          <dd>
            <UBadge color="neutral" variant="subtle">{{
              status(hook.event)
            }}</UBadge>
          </dd>
        </dl>
        <UAlert
          v-if="hook.conflicts.length"
          color="warning"
          variant="subtle"
          icon="i-lucide-triangle-alert"
          :title="t('conflicts')"
          :description="hook.conflicts.join(' · ')"
          :actions="
            hook.repairable
              ? [
                  {
                    label: t('fixTimeout'),
                    to: reviewPath,
                    color: 'neutral',
                    variant: 'outline',
                    class: 'text-left whitespace-normal',
                  },
                ]
              : []
          "
          class="wrap-anywhere"
        />
      </li>
    </ul>
  </div>
</template>
