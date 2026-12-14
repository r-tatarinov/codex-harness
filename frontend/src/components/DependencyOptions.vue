<script setup lang="ts">
import { computed } from "vue";
import { prepareNuxt, state } from "../app";
import { t } from "../i18n";
import { selected } from "../selection";
import type { Manager } from "../types";

const managers: Manager[] = ["npm", "pnpm", "yarn"];
const shared = computed(() => state.catalog.shared_root);
const manager = computed(
  () => state.draft.package_manager ?? state.catalog.manager,
);
const missing = computed(() =>
  selected.value.filter((tool) => !tool.available),
);
const managerMissing = computed(
  () =>
    !state.project.node ||
    (manager.value
      ? !state.project.managers.includes(manager.value)
      : !state.project.managers.length),
);
const options = computed(() => {
  const detected = state.catalog.manager;
  const auto = detected ? t("wAuto") + " · " + detected : t("wAuto");
  return [
    { value: "auto" as const, label: auto, disabled: state.catalog.conflict },
    ...managers.map((value) => ({
      value,
      label: value,
      disabled: !state.project.managers.includes(value),
    })),
  ];
});

function choose(value: Manager | "auto"): void {
  state.draft.package_manager = value === "auto" ? null : value;
  state.draft.install_deps = false;
}
</script>

<template>
  <div class="space-y-5">
    <UAlert
      v-if="!missing.length && !state.catalog.packages.length"
      :title="t('wDependenciesReady')"
      icon="i-lucide-circle-check"
      variant="subtle"
      color="success"
    />
    <section v-if="missing.length" class="space-y-2">
      <h3 class="font-medium text-highlighted">
        {{ t("wMissingDependencies") }}
      </h3>
      <dl class="divide-y divide-default text-sm">
        <div
          v-for="tool in missing"
          :key="tool.id"
          class="grid gap-1 py-2 sm:grid-cols-3"
        >
          <dt>{{ tool.name }}</dt>
          <dd
            class="font-mono text-xs text-warning wrap-anywhere sm:col-span-2"
          >
            {{ tool.missing.join(", ") || t("missing") }}
          </dd>
        </div>
      </dl>
    </section>
    <p
      v-if="missing.length || state.catalog.packages.length"
      class="text-sm text-muted"
    >
      {{ shared ? t("wSharedHelp") : t("wInstallHelp") }}
    </p>
    <section v-if="state.catalog.packages.length" class="space-y-4">
      <h3 class="font-medium text-highlighted">{{ t("wPlannedPackages") }}</h3>
      <p v-if="shared" class="font-mono text-sm wrap-anywhere">
        npm · {{ shared }}
      </p>
      <div class="flex flex-wrap gap-1.5">
        <UBadge
          v-for="pkg in state.catalog.packages"
          :key="pkg"
          color="neutral"
          variant="subtle"
          class="font-mono whitespace-normal wrap-anywhere"
          >{{ pkg }}</UBadge
        >
      </div>
      <UAlert
        v-if="state.catalog.conflict && !state.draft.package_manager"
        :title="t('wLockConflict')"
        icon="i-lucide-triangle-alert"
        variant="soft"
        color="warning"
      />
      <URadioGroup
        v-if="!shared"
        name="manager"
        :legend="t('wManager')"
        :model-value="state.draft.package_manager ?? 'auto'"
        :items="options"
        orientation="horizontal"
        :ui="{ fieldset: 'flex-wrap gap-4' }"
        @update:model-value="choose"
      />
      <p v-if="managerMissing" class="text-sm text-warning">
        {{ t("wManagerMissing") }}
      </p>
      <UCheckbox
        :model-value="state.draft.install_deps"
        name="install_deps"
        :label="shared ? t('wAllowShared') : t('wAllowInstall')"
        :description="shared ? t('wSharedPermission') : t('wInstallPermission')"
        :disabled="!manager || managerMissing"
        @update:model-value="state.draft.install_deps = $event === true"
      />
      <ULink
        v-if="shared"
        to="https://www.sonarsource.com/license/ssal/"
        target="_blank"
        class="text-sm"
        >{{ t("wSonarTerms") }}</ULink
      >
    </section>
    <UCheckbox
      v-if="!shared && state.draft.settings.languages.includes('nuxt')"
      :model-value="state.draft.settings.prepare_nuxt"
      name="prepare_nuxt"
      :label="t('wPrepare')"
      :description="t('nuxtPermission')"
      :disabled="state.busy"
      @update:model-value="prepareNuxt($event === true)"
    />
  </div>
</template>
