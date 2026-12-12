<script setup lang="ts">
import { computed, onMounted, ref, toRaw } from "vue";
import { request } from "../api";
import { inheritedSettings, run, savedDraft, state } from "../app";
import { t } from "../i18n";
import type { Profile, ProfileName } from "../types";
import { technologies } from "../selection";

defineProps<{ wizard?: boolean }>();

const profiles = ref<Profile[]>([]);
const pending = ref<ProfileName>();
const defaults = computed(() =>
  profiles.value.find((profile) =>
    inheritedSettings.value
      ? profile.id === inheritedSettings.value.profile
      : profile.default,
  ),
);
const resetOpen = ref(false);

const settings = computed(() => state.draft.settings);
const overrides = computed(() => Object.keys(settings.value.rules));
const items = computed(() => {
  const hints = {
    strict: t("wStrict"),
    recommended: t("wRecommended"),
    custom: t("wCustom"),
  };
  return profiles.value.map(({ id }) => ({
    value: id,
    label: t(id),
    description: hints[id],
  }));
});

function restore(): void {
  if (!defaults.value) return;
  settings.value.profile = defaults.value.id;
  settings.value.rules = structuredClone(
    toRaw(inheritedSettings.value?.rules ?? {}),
  );
  settings.value.limits = { ...inheritedSettings.value?.limits };
  resetOpen.value = false;
}

async function load(): Promise<void> {
  await run(async () => {
    profiles.value = await request("/profiles");
  });
}

function select(profile: ProfileName): void {
  if (overrides.value.length && profile !== "custom") {
    pending.value = profile;
    return;
  }
  settings.value.profile = profile;
}

function removeOverrides(): void {
  if (!pending.value) return;
  settings.value.rules = {};
  settings.value.profile = pending.value;
  pending.value = undefined;
}

const comparisons = computed(() => {
  const metrics = new Set(
    profiles.value.flatMap(({ limits }) => Object.keys(limits)),
  );
  const technologiesWithRules = technologies.value.filter(({ value }) =>
    profiles.value.some(({ rules }) => value in rules),
  );
  return [
    ...technologiesWithRules.map(({ value }) => ({
      name: t(value),
      counts: profiles.value.map(({ rules }) => rules[value]),
    })),
    ...Array.from(metrics, (key) => ({
      name: key,
      counts: profiles.value.map(({ limits }) => limits[key]),
    })),
  ];
});

onMounted(load);
</script>

<template>
  <div class="space-y-4">
    <p class="text-sm text-muted">{{ t("wProfiles") }}</p>
    <URadioGroup
      v-if="profiles.length"
      :model-value="settings.profile"
      :items="items"
      :legend="t('profile')"
      :ui="{ legend: 'sr-only', container: 'self-center' }"
      name="profile"
      size="lg"
      variant="table"
      @update:model-value="select"
    >
      <template #label="{ item }">
        <span class="flex flex-wrap items-center gap-2">
          {{ item.label }}
          <UBadge
            v-if="item.value === defaults?.id"
            color="neutral"
            size="sm"
            variant="subtle"
          >
            {{ t("wDefault") }}
          </UBadge>
          <UBadge
            v-if="
              (state.draft.global_scope
                ? state.project.global_enabled
                : state.project.configured) &&
              item.value === savedDraft.settings.profile
            "
            color="neutral"
            size="sm"
            variant="subtle"
          >
            {{ t("active") }}
          </UBadge>
        </span>
      </template>
    </URadioGroup>
    <USkeleton v-else-if="state.busy" class="h-52" />
    <UButton v-else :label="t('retry')" variant="outline" @click="load" />
    <div class="flex flex-wrap items-center gap-2">
      <UButton
        v-if="settings.profile === 'custom' || !wizard"
        :label="t('rules')"
        :to="
          state.draft.global_scope
            ? '/global?tab=rules'
            : {
                path: '/rules',
                query: { from: wizard ? 'profile' : undefined },
              }
        "
        icon="i-lucide-list-checks"
        color="neutral"
        variant="outline"
      />
      <UModal
        v-if="!wizard && defaults"
        v-model:open="resetOpen"
        :title="t('wRestoreProfile')"
        :description="t('wRestoreNotice')"
      >
        <UButton
          icon="i-lucide-rotate-ccw"
          color="neutral"
          variant="outline"
          :label="t('wRestoreProfile')"
        />
        <template #footer>
          <UButton
            color="neutral"
            variant="outline"
            :label="t('cancel')"
            @click="resetOpen = false"
          />
          <UButton :label="t('reset')" @click="restore" />
        </template>
      </UModal>
      <UButton
        v-if="wizard"
        :label="t('wCompare')"
        to="/profiles?from=profile"
        icon="i-lucide-columns-3"
        color="neutral"
        variant="ghost"
      />
    </div>

    <section v-if="!wizard && comparisons.length" class="space-y-3">
      <h2 class="text-base font-semibold text-highlighted">
        {{ t("wCompare") }}
      </h2>
      <p class="text-sm text-muted">{{ t("wComparisonHint") }}</p>
      <table class="w-full table-fixed text-start text-xs sm:text-sm">
        <caption class="sr-only">
          {{
            t("wCompare")
          }}
        </caption>
        <thead class="text-muted">
          <tr>
            <th class="w-1/3 py-2 text-start font-medium" scope="col">
              {{ t("wRule") }}
            </th>
            <th
              v-for="profile in profiles"
              :key="profile.id"
              class="p-1 text-end font-medium wrap-anywhere"
              scope="col"
            >
              <template v-if="profile.id === 'recommended'">
                <span class="max-sm:sr-only">{{ t(profile.id) }}</span>
                <span class="sm:hidden" aria-hidden="true">{{
                  t("wShortRecommended")
                }}</span>
              </template>
              <template v-else>{{ t(profile.id) }}</template>
            </th>
          </tr>
        </thead>
        <tbody class="divide-y divide-default border-y border-default">
          <tr v-for="row in comparisons" :key="row.name">
            <th
              scope="row"
              class="py-2 text-start font-mono text-xs font-normal wrap-anywhere"
            >
              {{ row.name }}
            </th>
            <td
              v-for="(count, index) in row.counts"
              :key="index"
              class="p-1 text-end font-mono tabular-nums"
            >
              {{ count ?? "—" }}
            </td>
          </tr>
        </tbody>
      </table>
    </section>
    <UModal
      :open="!!pending"
      :title="t('wRemoveOverrides')"
      :description="t('wRemoveNotice')"
      @update:open="pending = undefined"
    >
      <template #body
        ><code class="text-sm wrap-anywhere">{{
          overrides.join(", ")
        }}</code></template
      >
      <template #footer>
        <UButton
          color="neutral"
          variant="outline"
          :label="t('cancel')"
          @click="pending = undefined"
        />
        <UButton color="error" :label="t('discard')" @click="removeOverrides" />
      </template>
    </UModal>
  </div>
</template>
