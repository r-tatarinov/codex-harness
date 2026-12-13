<script setup lang="ts">
import { t } from "../i18n";
import type { Message } from "../i18n";
import type { Check, Status } from "../types";

defineProps<{ checks: Check[] }>();
const colors = {
  PASS: "success",
  FAIL: "error",
  UNKNOWN: "warning",
} as const satisfies Record<Status, string>;

const categories: Record<string, Message> = {
  "Entry points": "entryPoints",
  Package: "package",
  Configuration: "wConfiguration",
  Trust: "clientTrust",
  "Quality config": "qualityConfig",
  "Project policy": "projectPolicy",
  "Global policy": "globalPolicy",
  "State storage": "stateStorage",
  "Hook protocol": "hookProtocol",
  "Runtime smoke": "runtimeSmoke",
};

function category(name: string): string {
  const key = categories[name];
  return key ? t(key) : name;
}

function detail(check: Check): string {
  if (check.status === "UNKNOWN" && check.name === "Codex")
    return t("missingCommand");
  if (check.status === "UNKNOWN" && check.name === "Trust")
    return t("trustHint");
  return check.detail;
}
</script>

<template>
  <ul class="divide-y divide-default text-sm">
    <li
      v-for="check in checks"
      :key="check.name"
      class="grid gap-1 py-3 sm:grid-cols-[11rem_1fr] sm:gap-4"
    >
      <div class="flex items-start justify-between gap-2">
        <span class="font-medium text-highlighted wrap-anywhere">{{
          category(check.name)
        }}</span>
        <UBadge size="sm" :color="colors[check.status]" variant="subtle">{{
          check.status
        }}</UBadge>
      </div>
      <p class="min-w-0 text-muted whitespace-pre-wrap wrap-anywhere">
        {{ detail(check) }}
      </p>
    </li>
  </ul>
</template>
