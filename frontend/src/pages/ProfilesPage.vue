<script setup lang="ts">
import { computed } from "vue";
import { useRoute } from "vue-router";
import ProfileChoice from "../components/ProfileChoice.vue";
import { state } from "../app";
import { t } from "../i18n";

const route = useRoute();
const settings = computed(() => state.draft.settings);
const overrides = computed(() => ({
  ...settings.value.rules,
  ...settings.value.limits,
}));
</script>

<template>
  <div class="mx-auto w-full max-w-4xl space-y-6">
    <UButton
      v-if="route.query.from === 'profile'"
      :label="t('wReturnWizard')"
      to="/installation?step=profile"
      icon="i-lucide-arrow-left"
      color="neutral"
      variant="outline"
    />
    <ProfileChoice />
    <section v-if="Object.keys(overrides).length" class="space-y-3">
      <h2 class="font-semibold text-highlighted">{{ t("wOverrides") }}</h2>
      <dl class="divide-y divide-default text-sm">
        <div
          v-for="(value, key) in overrides"
          :key="key"
          class="grid gap-1 py-2 font-mono wrap-anywhere sm:grid-cols-2 sm:gap-4"
        >
          <dt>{{ key }}</dt>
          <dd class="text-muted">{{ JSON.stringify(value) }}</dd>
        </div>
      </dl>
    </section>
  </div>
</template>
