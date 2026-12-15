<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useNow, useIntervalFn } from "@vueuse/core";
import { request } from "../api";
import { state } from "../app";
import { t } from "../i18n";
import { info } from "../agent/chat";
import AllowanceList from "./AllowanceList.vue";
import ResetCredits from "./ResetCredits.vue";
import type { AccountInfo } from "./types";

const now = useNow({ scheduler: (cb) => useIntervalFn(cb, 1000) });
const globalScope = state.project.id === "global";
const data = ref<AccountInfo>();
const loading = ref(false);
const busy = ref(false);
const error = ref(false);
const account = computed(() => data.value?.account);
const balance = computed(() => {
  const credits = data.value?.limits?.rateLimits.credits;
  if (!credits) return t("noUsage");
  if (credits.unlimited) return t("unlimited");
  if (credits.balance?.trim()) return credits.balance;
  return t(credits.hasCredits ? "balanceUnknown" : "noBalance");
});
const pages = {
  billingSite: "https://chatgpt.com/#settings/Billing",
  creditSite: "https://chatgpt.com/codex/settings/usage",
  orgBilling: "https://chatgpt.com/admin/billing",
};
const destination = ref<keyof typeof pages>();
async function refresh(): Promise<void> {
  if (!globalScope || loading.value || busy.value) return;
  loading.value = true;
  error.value = false;
  try {
    data.value = await request("/account");
    if (info.value)
      info.value = {
        ...info.value,
        limits: data.value.limits?.rateLimits ?? null,
      };
  } catch {
    error.value = true;
  } finally {
    loading.value = false;
  }
}
onMounted(refresh);
</script>
<template>
  <div
    v-if="globalScope"
    class="mx-auto w-full max-w-4xl text-sm divide-y divide-default space-y-6"
  >
    <div class="flex flex-wrap items-center justify-between gap-3 pb-5">
      <div class="min-w-0">
        <h1 class="text-lg font-semibold text-highlighted wrap-anywhere">
          {{ account?.email ?? t("accountActivity") }}
        </h1>
        <div v-if="account" class="flex items-center flex-wrap gap-2 mt-1">
          <UBadge color="neutral" variant="subtle">{{ account.type }}</UBadge>
          <UBadge v-if="account.planType" variant="subtle" class="capitalize">{{
            account.planType
          }}</UBadge>
          <span v-if="account.workspaceName">{{ account.workspaceName }}</span>
        </div>
      </div>
      <UButton
        icon="i-lucide-refresh-cw"
        variant="outline"
        color="neutral"
        :loading="loading"
        :disabled="busy"
        @click="refresh"
        >{{ t("refresh") }}</UButton
      >
    </div>
    <UAlert
      v-if="error"
      color="error"
      variant="subtle"
      :title="t('readFailed')"
    />
    <div v-else-if="!data" class="space-y-4">
      <USkeleton class="h-6 w-44" /><USkeleton class="h-16" />
    </div>
    <UAlert
      v-else-if="!account"
      :title="t('signInCodex')"
      icon="i-lucide-user"
      variant="subtle"
      color="neutral"
    />
    <p v-else-if="account.type !== 'chatgpt'" class="text-muted">
      {{ t("noUsage") }}
    </p>
    <template v-else>
      <AllowanceList
        v-if="data.limits"
        :now="now"
        class="pb-6"
        :limits="data.limits"
      />
      <p v-else>{{ t("noUsage") }}</p>
      <ResetCredits
        :now="now"
        :data="data"
        :loading="loading"
        class="pb-6"
        @refresh="refresh"
        @busy="busy = $event"
      />
      <section class="flex flex-wrap justify-between items-center gap-4 pb-6">
        <div>
          <h2 class="font-semibold text-highlighted">{{ t("moreCredits") }}</h2>
          <p class="text-lg tabular-nums mt-1">
            {{ balance }}
          </p>
        </div>
        <div class="flex flex-wrap gap-2">
          <UButton
            to="/usage?view=limits"
            color="neutral"
            variant="ghost"
            icon="i-lucide-chart-line"
            >{{ t("creditHistory") }}</UButton
          >
          <UButton
            color="neutral"
            variant="outline"
            trailing-icon="i-lucide-external-link"
            @click="destination = 'creditSite'"
            >{{ t("creditSite") }}</UButton
          >
        </div>
      </section>
      <section class="space-y-3 pb-5">
        <h2 class="font-semibold text-highlighted">{{ t("billing") }}</h2>
        <p class="text-muted">{{ t("renewalInfo") }}</p>
        <div class="flex flex-wrap gap-2">
          <UButton
            color="neutral"
            variant="outline"
            trailing-icon="i-lucide-external-link"
            @click="destination = 'billingSite'"
            >{{ t("billingSite") }}</UButton
          >
          <UButton
            v-if="account.workspaceName"
            color="neutral"
            variant="outline"
            trailing-icon="i-lucide-external-link"
            @click="destination = 'orgBilling'"
            >{{ t("orgBilling") }}</UButton
          >
          <UButton
            color="neutral"
            variant="ghost"
            trailing-icon="i-lucide-external-link"
            @click="destination = 'creditSite'"
            >{{ t("usageSite") }}</UButton
          >
        </div>
      </section>
    </template>
    <UModal
      :open="!!destination"
      :title="destination ? t(destination) : t('billing')"
      :description="t('externalBilling')"
      @update:open="destination = undefined"
    >
      <template #footer>
        <UButton
          variant="outline"
          color="neutral"
          @click="destination = undefined"
          >{{ t("cancel") }}</UButton
        >
        <UButton
          v-if="destination"
          :href="pages[destination]"
          target="_blank"
          rel="noopener noreferrer"
          trailing-icon="i-lucide-external-link"
          @click="destination = undefined"
          >{{ t("goToOpenAI") }}</UButton
        >
      </template>
    </UModal>
  </div>
  <UAlert v-else color="neutral" variant="subtle" :title="t('billingScope')" />
</template>
