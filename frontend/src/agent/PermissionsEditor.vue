<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { request } from "../api";
import { t, type Message } from "../i18n";
import type {
  PermissionScope,
  PermissionCategory,
  PermissionValues,
  PermissionView,
} from "./permissionTypes";

const props = defineProps<{ workspace: string; thread?: string }>();
const scope = computed<PermissionScope>(() => ({
  workspace: props.workspace,
  thread: props.thread ?? null,
}));
const view = ref<PermissionView>();
const values = ref<PermissionValues>({});
const loading = ref(false);
const error = ref("");
const saved = ref(false);
const preview = ref<PermissionView>();
const review = ref(false);
const inherited = "inherit";
const categories = [
  "sandbox_approval",
  "rules",
  "mcp_elicitations",
  "request_permissions",
  "skill_approval",
] as const;
const policyLabels = {
  "on-request": "policy_on_request",
  never: "policy_never",
  granular: "policy_granular",
  untrusted: "policy_untrusted",
} as const;
const reviewerLabels = {
  user: "reviewer_user",
  auto_review: "reviewer_auto_review",
} as const;
const policy = computed({
  get: () =>
    typeof values.value.approval_policy === "object" &&
    values.value.approval_policy
      ? "granular"
      : (values.value.approval_policy ?? inherited),
  set: (value: string) => {
    if (value === "granular") {
      values.value.approval_policy = {
        granular: {
          sandbox_approval: true,
          rules: true,
          mcp_elicitations: true,
          request_permissions: true,
          skill_approval: true,
        },
      };
      return;
    }
    if (value === "on-request" || value === "never")
      values.value.approval_policy = value;
    else values.value.approval_policy = null;
  },
});
const policies = computed(() => [
  { value: inherited, label: t("inheritPermissions") },
  ...(view.value?.values.approval_policy === "untrusted"
    ? [{ value: "untrusted", label: t("policy_untrusted"), disabled: true }]
    : []),
  ...(["on-request", "never", "granular"] as const).map((value) => ({
    value,
    label: t(policyLabels[value]),
    disabled:
      !!view.value?.requirements.allowedApprovalPolicies &&
      !view.value.requirements.allowedApprovalPolicies.some((entry) =>
        value === "granular" ? typeof entry === "object" : entry === value,
      ),
  })),
]);
const reviewers = computed(() => [
  { value: inherited, label: t("inheritPermissions") },
  ...(["user", "auto_review"] as const).map((value) => ({
    value,
    label: t(reviewerLabels[value]),
    disabled:
      !!view.value?.requirements.allowedApprovalsReviewers &&
      !view.value.requirements.allowedApprovalsReviewers.includes(value),
  })),
]);
const profiles = computed(() => [
  { value: inherited, label: t("inheritPermissions"), disabled: false },
  ...(view.value?.profiles ?? []).map((profile) => ({
    value: profile.id,
    label: profileLabel(profile.id),
    disabled:
      !profile.allowed ||
      (!!props.thread &&
        props.workspace === "global" &&
        ![":read-only", ":workspace"].includes(profile.id)),
  })),
]);
function profileLabel(value: string): string {
  const labels: Record<string, Message> = {
    ":read-only": "access_read_only",
    ":workspace": "access_workspace",
    ":danger-full-access": "access_full",
  };
  const label = labels[value];
  return label ? t(label) : value;
}
function categoryLabel(value: PermissionCategory): string {
  const labels = {
    sandbox_approval: "permission_sandbox_approval",
    rules: "permission_rules",
    mcp_elicitations: "permission_mcp_elicitations",
    request_permissions: "permission_request_permissions",
    skill_approval: "permission_skill_approval",
  } as const;
  return t(labels[value]);
}
function sourceLabel(key: string): string {
  const value = view.value?.sources[key];
  if (value === "user") return t("source_user");
  if (value === "project") return t("source_project");
  if (value === "chat") return t("source_chat");
  return t(
    ["mdm", "system", "enterpriseManaged"].includes(value ?? "")
      ? "source_managed"
      : "source_codex",
  );
}
function effective(key: keyof PermissionValues): string {
  const value = view.value?.effective[key];
  if (!value) return t("codexDefaults");
  if (typeof value === "object") return t("policy_granular");
  if (key === "default_permissions") return profileLabel(value);
  const labels: Record<string, Message> =
    key === "approval_policy" ? policyLabels : reviewerLabels;
  const label = labels[value];
  return label ? t(label) : value;
}
async function perform(action: () => Promise<void>): Promise<void> {
  if (loading.value) return;
  loading.value = true;
  error.value = "";
  try {
    await action();
  } catch (e) {
    error.value = e instanceof Error ? e.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}
async function load(): Promise<void> {
  const selected = scope.value;
  const result = await request("/permissions/read", selected);
  if (
    selected.workspace !== props.workspace ||
    selected.thread !== (props.thread ?? null)
  )
    return;
  view.value = result;
  values.value = structuredClone(result.values);
  saved.value = false;
}
async function prepare(): Promise<void> {
  preview.value = await request("/permissions/preview", {
    ...scope.value,
    values: values.value,
  });
  if (preview.value.revision !== view.value?.revision) {
    throw new Error(t("permissionsChanged"));
  }
  review.value = true;
}
async function apply(): Promise<void> {
  if (!preview.value) return;
  const result = await request("/permissions/apply", {
    ...scope.value,
    values: values.value,
    revision: preview.value.revision,
    confirmed: true,
  });
  view.value = result;
  values.value = structuredClone(result.values);
  review.value = false;
  saved.value = true;
}
watch(scope, () => perform(load), { immediate: true });
watch(
  values,
  () => {
    saved.value = false;
  },
  { deep: true, flush: "sync" },
);
</script>
<template>
  <div class="space-y-4">
    <p class="text-sm text-muted">
      {{
        t(
          thread
            ? "permissionsThread"
            : workspace === "global"
              ? "permissionsGlobal"
              : "permissionsWorkspace",
        )
      }}
    </p>
    <UAlert v-if="error" color="error" variant="soft" :title="error" />
    <UProgress v-if="loading" :aria-label="t('loading')" />
    <UButton v-if="!view && !loading" loading-auto @click="perform(load)">{{
      t("retry")
    }}</UButton>
    <template v-if="view">
      <UAlert
        v-for="warning in view.warnings"
        :key="warning"
        color="warning"
        variant="soft"
        :title="
          warning === 'generalPermissionRestriction'
            ? t('generalPermissionRestriction')
            : warning
        "
      />
      <fieldset :disabled="loading" class="space-y-4">
        <UFormField
          :label="t('permissionPolicy')"
          :description="
            effective('approval_policy') +
            ' · ' +
            sourceLabel('approval_policy')
          "
        >
          <USelect v-model="policy" :items="policies" class="w-full" />
        </UFormField>
        <div
          v-if="
            typeof values.approval_policy === 'object' && values.approval_policy
          "
          class="space-y-2"
        >
          <p class="text-sm text-muted">{{ t("granularPermissions") }}</p>
          <USwitch
            v-for="category in categories"
            :key="category"
            :model-value="values.approval_policy.granular[category]"
            :label="categoryLabel(category)"
            @update:model-value="
              values.approval_policy.granular[category] = $event ?? false
            "
          />
        </div>
        <UFormField
          :label="t('permissionReviewer')"
          :description="
            effective('approvals_reviewer') +
            ' · ' +
            sourceLabel('approvals_reviewer')
          "
        >
          <USelect
            :model-value="values.approvals_reviewer || inherited"
            :items="reviewers"
            class="w-full"
            @update:model-value="
              values.approvals_reviewer =
                $event === inherited ? null : ($event as 'user' | 'auto_review')
            "
          />
        </UFormField>
        <UFormField
          :label="t('permissionAccess')"
          :description="
            effective('default_permissions') +
            ' · ' +
            sourceLabel('default_permissions')
          "
        >
          <USelect
            :model-value="values.default_permissions || inherited"
            :items="profiles"
            class="w-full"
            @update:model-value="
              values.default_permissions = $event === inherited ? null : $event
            "
          />
        </UFormField>
        <p class="text-sm text-muted">{{ t("neverPermissions") }}</p>
        <UAlert
          v-if="values.default_permissions === ':danger-full-access'"
          color="warning"
          variant="soft"
          :title="t('fullPermissions')"
        />
        <div class="flex flex-wrap gap-2">
          <UButton loading-auto @click="perform(prepare)">{{
            t(saved ? "chatSaved" : "save")
          }}</UButton>
          <UButton color="neutral" variant="outline" @click="values = {}">{{
            t("inheritPermissions")
          }}</UButton>
          <UButton
            color="neutral"
            variant="ghost"
            loading-auto
            @click="perform(load)"
            >{{ t("refresh") }}</UButton
          >
        </div>
      </fieldset>
    </template>
    <UModal v-model:open="review" :title="t('preview')" :dismissible="!loading">
      <template #body>
        <UAlert v-if="error" color="error" :title="error" />
        <p class="text-sm mb-3">{{ t("permissionsNextTurn") }}</p>
        <UAlert
          v-if="preview?.migration"
          color="warning"
          :title="t('permissionsMigration')"
          class="mb-3"
        />
        <pre class="text-xs whitespace-pre-wrap wrap-anywhere">{{
          preview?.diff || t("permissionsNoChanges")
        }}</pre>
      </template>
      <template #footer
        ><UButton
          :loading="loading"
          :disabled="loading"
          @click="perform(apply)"
          >{{ t("applyPermissions") }}</UButton
        ></template
      >
    </UModal>
  </div>
</template>
