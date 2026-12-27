<script setup lang="ts">
import { computed, onMounted, reactive, toRaw, toRefs, watch } from "vue";
import { request } from "../../api";
import { t } from "../../i18n";
import { profileDrafts, type ProfileDraft } from "../drafts";
import { profileItems } from "./labels";
import RoleAssignment from "./RoleAssignment.vue";

const { workspace } = defineProps<{ workspace: string }>();
const draft = reactive<ProfileDraft>(
  profileDrafts.get(workspace) ?? {
    view: undefined,
    models: [],
    selected: "",
    enabled: false,
    inherited: false,
    saved: "",
    busy: false,
    error: "",
  },
);
const { view, models, selected, enabled, inherited, busy, error } =
  toRefs(draft);
const toast = useToast();
const profile = computed(() => view.value?.profiles[selected.value]);
const description = computed(() => {
  switch (selected.value) {
    case "low":
      return t("lowDescription");
    case "medium":
      return t("mediumDescription");
    case "max":
      return t("maxDescription");
    default:
      return "";
  }
});
const editable = computed(
  () => view.value?.local.includes(selected.value) ?? false,
);
const applied = computed(() => {
  const saved = view.value;
  if (!enabled.value || selected.value !== saved?.selected) return null;
  return saved.active;
});
const invalid = computed(() =>
  view.value?.local.some((key) => !view.value?.profiles[key]?.name.trim()),
);
const choice = computed(() => {
  if (inherited.value) return "inherit";
  return enabled.value ? selected.value : "codex";
});

const changes = computed(() => {
  const data = view.value;
  if (!data) return;
  const profiles = Object.fromEntries(
    Object.entries(data.profiles).filter(([id]) => data.local.includes(id)),
  );
  return { workspace, profiles, choice: choice.value, revision: data.revision };
});
const signature = computed(() => JSON.stringify(changes.value));
const changed = computed(() => !!view.value && signature.value !== draft.saved);

watch(changed, (dirty) => {
  if (dirty) profileDrafts.set(workspace, draft);
  else profileDrafts.delete(workspace);
});

function selectProfile(key: string): void {
  selected.value = key;
  enabled.value = key !== "codex";
  if (!enabled.value && view.value) {
    const { profiles, preferred } = view.value;
    selected.value = profiles[preferred] ? preferred : "medium";
  }
}
function inherit(): void {
  inherited.value = true;
  selectProfile(view.value?.inherited ?? "codex");
}
function copy(): void {
  if (!view.value || !profile.value) return;
  const key = crypto.randomUUID();
  const copy = structuredClone(toRaw(profile.value));
  copy.name = copy.name.slice(0, 52) + " · " + t("copySuffix");
  view.value.profiles[key] = copy;
  view.value.local.push(key);
  inherited.value = false;
  selectProfile(key);
}
function remove(): void {
  const data = view.value;
  if (!data || !editable.value || !window.confirm(t("deleteProfileHint")))
    return;
  data.profiles = Object.fromEntries(
    Object.entries(data.profiles).filter(([id]) => id !== selected.value),
  );
  data.local = data.local.filter((key) => key !== selected.value);
  if (workspace === "global") selectProfile("codex");
  else inherit();
}
async function load(save = false): Promise<void> {
  busy.value = true;
  error.value = "";
  try {
    if (save && changes.value) {
      view.value = await request("/orchestration/apply", changes.value);
      toast.add({ title: t("profileSaved"), icon: "i-lucide-check" });
    } else {
      view.value = await request("/orchestration/read", { workspace });
      models.value = view.value.models ?? [];
    }
    inherited.value = view.value.choice === "inherit";
    selectProfile(view.value.selected);
    draft.saved = signature.value;
    profileDrafts.delete(workspace);
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("requestFailed");
  } finally {
    busy.value = false;
  }
}
onMounted(async () => {
  if (!view.value) await load();
});
</script>
<template>
  <section class="space-y-4">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2">
        <UIcon name="i-lucide-network" class="size-5 text-primary" />
        <h2 class="text-base font-semibold text-highlighted">
          {{ t("orchestration") }}
        </h2>
        <UBadge v-if="changed" color="warning" variant="subtle">{{
          t("unsaved")
        }}</UBadge>
        <UBadge v-else-if="inherited" variant="subtle" color="neutral">{{
          t("inherited")
        }}</UBadge>
      </div>
      <div class="flex gap-2 items-center">
        <UButton
          v-if="view"
          color="neutral"
          variant="ghost"
          icon="i-lucide-rotate-ccw"
          :label="t('reset')"
          :disabled="busy"
          @click="load()"
        />
        <UButton
          icon="i-lucide-check"
          :loading="busy"
          :label="t('save')"
          :disabled="!changed || invalid || !profile"
          @click="load(true)"
        />
      </div>
    </header>
    <UAlert
      v-if="error"
      color="error"
      variant="soft"
      :title="error"
      :actions="view ? [] : [{ label: t('retry'), onClick: () => load() }]"
    />
    <UAlert
      v-if="view?.warning && choice === view.choice"
      color="warning"
      variant="soft"
      :title="t(view.warning)"
    />
    <template v-if="view && profile">
      <fieldset :disabled="busy" class="min-w-0 space-y-4">
        <div class="rounded-lg border border-default p-4 space-y-3">
          <div class="flex flex-wrap items-center gap-3">
            <USwitch
              v-model="enabled"
              :label="t('useOrchestration')"
              @update:model-value="inherited = false"
            />
            <UButton
              v-if="workspace !== 'global' && !inherited"
              variant="link"
              size="sm"
              :label="t('restoreGlobal')"
              @click="inherit"
            />
            <span v-if="!enabled" class="ms-auto text-muted text-sm">{{
              t("nativeCodex")
            }}</span>
          </div>
          <p class="text-sm text-muted">
            {{ enabled ? t("profileHelp") : t("profileNativeHelp") }}
          </p>
          <div v-if="enabled" class="flex flex-wrap gap-2 items-center">
            <USelect
              :model-value="selected"
              :items="profileItems(view.profiles)"
              :aria-label="t('profileChoice')"
              class="w-full sm:w-48"
              @update:model-value="
                (value) => {
                  inherited = false;
                  selectProfile(value);
                }
              "
            />
            <UButton
              color="neutral"
              variant="outline"
              icon="i-lucide-copy-plus"
              :label="t('profileCopy')"
              :disabled="view.local.length >= 64"
              @click="copy"
            />
            <UButton
              v-if="editable"
              color="error"
              variant="ghost"
              icon="i-lucide-trash-2"
              :aria-label="t('deleteProfile')"
              @click="remove"
            />
            <span v-if="description" class="text-sm text-muted">{{
              description
            }}</span>
            <span v-if="!editable" class="sm:ms-auto text-muted"
              >{{ t("parallelLimit") }} · {{ profile.parallel }}</span
            >
          </div>
          <div
            v-if="enabled && editable"
            class="grid gap-3 sm:grid-cols-[1fr_auto]"
          >
            <UFormField :label="t('profileName')" required
              ><UInput v-model="profile.name" :maxlength="60" class="w-full"
            /></UFormField>
            <UFormField :label="t('parallelLimit')"
              ><UInputNumber
                v-model="profile.parallel"
                :min="1"
                :max="8"
                :step="1"
                class="w-36"
            /></UFormField>
          </div>
        </div>
        <template v-if="enabled">
          <p
            v-if="applied && applied.parallel < profile.parallel"
            class="text-warning"
          >
            {{ t("parallelLimit") }} · {{ profile.parallel }} →
            {{ applied.parallel }}
          </p>
          <div
            class="text-xs text-muted grid gap-x-3 sm:grid-cols-[minmax(11rem,1fr)_minmax(10rem,1fr)_8rem]"
          >
            <span>{{ t("roleLabel") }}</span><span class="hidden sm:block">{{
              t("modelChat")
            }}</span
            ><span class="hidden sm:block">{{ t("reasoning") }}</span>
          </div>
          <div
            v-if="profile.roles.coordinator"
            class="border-y border-default divide-y divide-default"
          >
            <RoleAssignment
              v-for="(value, role) in profile.roles"
              :key="selected + role"
              :model-value="value"
              :role="role"
              :editable="editable"
              :models="models"
              :primary="view.primary.includes(role)"
              :fallback="profile.roles.coordinator"
              :applied="applied?.roles[role]"
              @update:model-value="profile.roles[role] = $event"
            />
          </div>
          <p class="text-muted text-xs">
            {{ t("rolesHelp") }} {{ t("profileScope") }}
          </p>
        </template>
      </fieldset>
    </template>
  </section>
</template>
