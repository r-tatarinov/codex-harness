<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { request } from "../api";
import { state, run } from "../app";
import { t } from "../i18n";
import { bytes } from "./chat";
import type { Artifact, Cleanup } from "./types";
const { workspace } = defineProps<{ workspace: string }>();
const items = ref<Artifact[]>([]);
const selected = ref<string[]>([]);
const plan = ref<Cleanup>();
const inspected = ref<Artifact>();
const content = ref<string>();
const search = ref("");
const order = ref("size");
const filter = ref("*");
const kind = ref("*");
const result = ref<{ removed: number; errors: string[] }>();
const limited = ref(false);
const scanned = ref(false);
const groups = computed(() => [
  { label: t("allKinds"), value: "*" },
  ...Array.from(new Set(items.value.map((f) => f.kind)), (value) => ({
    label: value,
    value,
  })),
]);
const shown = computed(() =>
  items.value
    .filter(
      (f) =>
        (filter.value === "*" ||
          f.eligible === (filter.value === "eligible")) &&
        (kind.value === "*" || f.kind === kind.value) &&
        f.path.toLowerCase().includes(search.value.toLowerCase()),
    )
    .sort((a, b) =>
      order.value === "size" ? b.size - a.size : b.modified - a.modified,
    ),
);
const eligible = computed(() => shown.value.filter((f) => f.eligible));
const picked = computed(() =>
  eligible.value.filter((f) => selected.value.includes(f.id)),
);
watch([filter, kind, search], () => {
  selected.value = [];
  plan.value = undefined;
});
function total(files: Artifact[]): string {
  return bytes(files.reduce((sum, f) => sum + f.size, 0));
}
function reason(row: Artifact): string {
  if (row.reason === "tracked") return t("trackedReason");
  if (row.reason === "inUse") return t("inUseReason");
  if (row.reason === "unverified") return t("unverifiedReason");
  if (row.reason === "ownership") return t("ownershipReason");
  if (row.reason === "recent") return t("ageReason");
  return t("protectedReason");
}
async function scan(): Promise<void> {
  selected.value = [];
  plan.value = undefined;
  const data = await request("/storage", { workspace });
  items.value = data.items;
  limited.value = data.limited;
  scanned.value = true;
}
async function preview(keys: string[]): Promise<void> {
  inspected.value = undefined;
  await run(async () => {
    plan.value = await request("/storage/preview", { workspace, keys });
  });
}
async function remove(): Promise<void> {
  const id = plan.value?.id;
  if (!id) return;
  await run(async () => {
    const data = await request("/storage/remove", {
      workspace,
      key: id,
      confirmed: true,
    });
    result.value = data;
    await scan();
  });
  plan.value = undefined;
}
async function read(row: Artifact): Promise<void> {
  await run(async () => {
    const data = await request("/storage/read", { workspace, key: row.id });
    if (inspected.value?.id === row.id) content.value = data.text;
  });
}
</script>
<template>
  <section class="space-y-3 text-sm">
    <div class="flex items-center gap-2 flex-wrap">
      <h3 class="font-semibold me-auto">{{ t("storageChat") }}</h3>
      <UButton
        icon="i-lucide-folder-search"
        loading-auto
        :disabled="state.busy"
        @click="run(scan)"
        >{{ t("scanChat") }}</UButton
      >
    </div>
    <p class="text-muted">{{ t(scanned ? "cleanHint" : "scanHint") }}</p>
    <div v-if="result" role="status" class="wrap-anywhere">
      {{ t("freedChat") }} {{ bytes(result.removed) }}
      <p v-for="error in result.errors" :key="error" class="text-error">
        {{ error }}
      </p>
    </div>
    <template v-if="scanned">
      <p
        v-if="items.some((item) => item.reason === 'unverified')"
        class="text-warning"
      >
        {{ t("unverifiedReason") }}
      </p>
      <p v-if="limited" class="text-warning">{{ t("limitedChat") }}</p>
      <div class="flex flex-wrap gap-2 items-center">
        <UInput
          v-model="search"
          :placeholder="t('search')"
          icon="i-lucide-search"
          :aria-label="t('search')"
        />
        <USelect
          v-model="filter"
          :aria-label="t('status')"
          :items="[
            { value: '*', label: t('allFiles') },
            { value: 'eligible', label: t('removable') },
            { value: 'locked', label: t('protectedChat') },
          ]"
        />
        <USelect
          v-model="kind"
          :items="groups"
          :aria-label="t('storageChat')"
        />
        <USelect
          v-model="order"
          :items="[
            { label: t('sizeChat'), value: 'size' },
            { label: t('dateChat'), value: 'modified' },
          ]"
          :aria-label="t('sortChat')"
        />
      </div>
      <div class="flex flex-wrap gap-3 items-center">
        <span>{{ t("totalSize") }} · {{ total(shown) }}</span>
        <span>{{ t("removable") }} · {{ total(eligible) }}</span>
        <UButton
          v-if="eligible.length"
          color="neutral"
          variant="ghost"
          size="xs"
          @click="
            selected =
              selected.length === eligible.length
                ? []
                : eligible.map((f) => f.id)
          "
          >{{
            t(
              selected.length === eligible.length
                ? "clearSelection"
                : "selectEligible",
            )
          }}</UButton
        >
        <UButton
          v-if="picked.length"
          class="ms-auto"
          color="error"
          variant="outline"
          loading-auto
          :disabled="state.busy"
          @click="preview(selected)"
          >{{ t("removeChat") }} · {{ picked.length }} ·
          {{ total(picked) }}</UButton
        >
      </div>
      <div class="divide-y divide-default max-h-96 overflow-auto">
        <p v-if="!shown.length" class="text-muted">{{ t("noResults") }}</p>
        <div
          v-for="item in shown"
          :key="item.id"
          class="flex items-center gap-3 px-1 hover:bg-elevated"
        >
          <input
            v-if="item.eligible"
            v-model="selected"
            type="checkbox"
            class="accent-primary"
            :value="item.id"
            :aria-label="item.path"
          />
          <UIcon
            v-else
            name="i-lucide-lock"
            class="shrink-0 text-muted"
            :aria-label="t('protectedChat')"
          />
          <button
            class="min-w-0 flex-1 text-start cursor-pointer flex items-center flex-wrap gap-2 py-3 text-xs"
            @click="
              inspected = item;
              content = undefined;
            "
          >
            <UBadge variant="subtle" color="neutral">{{ item.kind }}</UBadge>
            <span class="font-mono min-w-32 flex-1 wrap-anywhere">{{
              item.path
            }}</span>
            <span v-if="item.eligible" class="text-primary">{{
              t("removable")
            }}</span>
            <span v-else class="text-muted">{{
              t("protectedChat")
            }}</span><span>{{ bytes(item.size) }}</span>
            <time class="text-muted">{{
              new Date(item.modified * 1000).toLocaleString()
            }}</time>
            <UIcon name="i-lucide-chevron-right" />
          </button>
        </div></div
    ></template>
    <UModal
      :open="!!inspected"
      :title="t('storageChat')"
      @update:open="inspected = undefined"
    >
      <template #body
        ><div v-if="inspected" class="space-y-4 text-sm">
          <p class="font-mono wrap-anywhere">{{ inspected.path }}</p>
          <p>
            {{
              inspected.kind === "directory"
                ? t("directoryEntry")
                : inspected.kind
            }}
            · {{ bytes(inspected.size) }} ·
            {{ new Date(inspected.modified * 1000).toLocaleString() }}
          </p>
          <p v-if="!inspected.eligible" class="text-muted">
            {{ reason(inspected) }}
          </p>
          <UButton
            v-if="inspected.readable"
            loading-auto
            variant="outline"
            @click="read(inspected)"
            >{{ t("previewText") }}</UButton
          >
          <pre
            v-if="content !== undefined"
            class="whitespace-pre-wrap wrap-anywhere text-xs"
            >{{ content }}</pre>
          <UButton
            v-if="inspected.eligible"
            loading-auto
            color="error"
            variant="outline"
            @click="preview([inspected.id])"
            >{{ t("removeChat") }}</UButton
          >
        </div></template
      ></UModal
    >
    <UModal
      :open="!!plan"
      :title="t('removeChat')"
      @update:open="plan = undefined"
    >
      <template #body
        ><div v-if="plan" class="font-mono text-xs wrap-anywhere">
          <p v-for="file in plan.files" :key="file">{{ file }}</p>
        </div></template
      >
      <template #footer
        ><UButton variant="outline" color="neutral" @click="plan = undefined">{{
          t("cancel")
        }}</UButton>
        <UButton v-if="plan" color="error" loading-auto @click="remove"
          >{{ t("removeChat") }} · {{ plan.files.length }} ·
          {{ bytes(plan.bytes) }}</UButton
        ></template
      >
    </UModal>
  </section>
</template>
