<script setup lang="ts">
import { computed, ref } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { request } from "../api";
import { t, type Message } from "../i18n";
import type { AccountInfo, ResetPreview } from "./types";
import { moment } from "./format";

const { data, loading, now } = defineProps<{
  now: Date;
  data: AccountInfo;
  loading: boolean;
}>();
const emit = defineEmits<{ refresh: []; busy: [value: boolean] }>();

const resets = computed(() => data.limits?.rateLimitResetCredits);
const available = computed(
  () =>
    resets.value?.credits?.filter(
      (item) =>
        item.status === "available" &&
        item.resetType === "codexRateLimits" &&
        (item.expiresAt === null || item.expiresAt * 1000 > now.getTime()),
    ) ?? [],
);
const preview = ref<ResetPreview>();
const open = ref(false);
const busy = ref(false);
const confirming = ref(false);
const notice = ref<Message>();
const failure = ref(false);
const locked = computed(() => busy.value || loading);
onBeforeRouteLeave(() => !confirming.value);

async function review(creditId: string | null): Promise<void> {
  if (locked.value) return;
  busy.value = true;
  emit("busy", true);
  notice.value = undefined;
  failure.value = false;
  try {
    preview.value = await request("/account/reset/preview", { creditId });
    open.value = true;
  } catch {
    failure.value = true;
    notice.value = "resetStale";
  } finally {
    busy.value = false;
    emit("busy", false);
  }
}
async function confirm(): Promise<void> {
  if (!preview.value || !open.value || locked.value) return;
  const { id } = preview.value;
  confirming.value = true;
  busy.value = true;
  emit("busy", true);
  try {
    const { outcome } = await request("/account/reset/confirm", {
      id,
      confirmed: true,
    });
    notice.value = outcome === "reset" ? "redeemed" : outcome;
  } catch {
    failure.value = true;
    notice.value = "resetUncertain";
  } finally {
    open.value = false;
    preview.value = undefined;
    confirming.value = false;
    busy.value = false;
    emit("busy", false);
    emit("refresh");
  }
}
</script>

<template>
  <section class="space-y-3">
    <h2 class="flex items-center gap-2 font-semibold text-highlighted">
      {{ t("resetsAvailable")
      }}<UBadge v-if="resets" variant="subtle" color="neutral">{{
        resets.availableCount
      }}</UBadge>
      <UIcon v-if="busy" name="i-lucide-loader-circle" class="animate-spin" />
    </h2>
    <UAlert
      v-if="notice"
      :color="failure ? 'warning' : 'info'"
      :title="t(notice)"
      variant="subtle"
    />
    <p v-if="!resets" class="text-muted">{{ t("noUsage") }}</p>
    <p v-else-if="!resets.availableCount" class="text-muted">
      {{ t("noCredit") }}
    </p>
    <div
      v-else-if="resets.credits === null && data.verified"
      class="flex flex-wrap gap-3 justify-between items-center"
    >
      <p class="max-w-prose text-muted">{{ t("autoSelectReset") }}</p>
      <UButton
        variant="outline"
        color="neutral"
        :disabled="locked"
        @click="review(null)"
        >{{ t("chooseReset") }}</UButton
      >
    </div>
    <template v-else-if="available.length && data.verified">
      <div
        v-for="item in available"
        :key="item.id"
        class="flex flex-wrap gap-3 justify-between items-center"
      >
        <div class="space-y-1 max-w-prose wrap-anywhere">
          <p v-if="item.title" class="font-medium">{{ item.title }}</p>
          <p v-if="item.description" class="text-muted">
            {{ item.description }}
          </p>
          <p class="text-xs">
            {{
              item.expiresAt
                ? t("expiry") + " " + moment(item.expiresAt)
                : t("noExpiry")
            }}
          </p>
        </div>
        <UButton
          variant="outline"
          color="neutral"
          :disabled="locked"
          @click="review(item.id)"
          >{{ t("chooseReset") }}</UButton
        >
      </div>
    </template>
    <p v-else class="text-muted">{{ t("noResetAccess") }}</p>
    <UModal
      v-model:open="open"
      :title="t('resetReview')"
      :dismissible="!confirming"
      :close="!confirming"
    >
      <template #body>
        <div v-if="preview" class="space-y-3 text-sm wrap-anywhere">
          <p>
            {{ preview.account.account?.email }} ·
            {{ preview.account.account?.planType }}
          </p>
          <p v-if="preview.credit">
            {{ preview.credit.title }} ·
            {{
              preview.credit.expiresAt
                ? t("expiry") + " " + moment(preview.credit.expiresAt)
                : t("noExpiry")
            }}
          </p>
          <UAlert
            v-else
            :title="t('autoSelectReset')"
            color="warning"
            variant="subtle"
          />
          <p>{{ t("resetCost") }}</p>
        </div>
      </template>
      <template #footer>
        <UButton
          variant="outline"
          color="neutral"
          autofocus
          :disabled="confirming"
          @click="open = false"
          >{{ t("cancel") }}</UButton
        >
        <UButton
          color="warning"
          :loading="confirming"
          :disabled="locked"
          @click="confirm"
          >{{ t("confirmReset") }}</UButton
        >
      </template>
    </UModal>
  </section>
</template>
