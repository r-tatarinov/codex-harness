<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { request } from "../api";
import { t } from "../i18n";
import { prompt, skillRevision } from "./chat";
import type { Skill } from "./skillTypes";

const props = defineProps<{
  workspace: string;
  thread?: string;
  selectable?: boolean;
}>();
const scope = computed(() => ({
  workspace: props.workspace,
  ...(props.thread ? { thread: props.thread } : {}),
}));
const skills = ref<Skill[]>([]);
const errors = ref<{ path: string; message: string }[]>([]);
const search = ref("");
const origin = ref("all");
const loading = ref(false);
const issue = ref("");
const visible = computed(() =>
  skills.value.filter(
    (skill) =>
      (origin.value === "all" || skill.scope === origin.value) &&
      (skill.name + " " + skill.description)
        .toLowerCase()
        .includes(search.value.toLowerCase()),
  ),
);
const scopes = computed(() => [
  { value: "all", label: t("allSkills") },
  { value: "user", label: t("globalSkills") },
  { value: "repo", label: t("workspaceSkills") },
  { value: "system", label: t("systemSkills") },
  { value: "admin", label: t("managedSkills") },
]);
async function perform(action: () => Promise<void>): Promise<void> {
  if (loading.value) return;
  loading.value = true;
  issue.value = "";
  try {
    await action();
  } catch (error) {
    issue.value = error instanceof Error ? error.message : t("requestFailed");
  } finally {
    loading.value = false;
  }
}
async function load(refresh = false): Promise<void> {
  const result = await request("/skills/list", {
    ...scope.value,
    refresh,
  });
  skills.value = result.skills;
  errors.value = result.errors;
}
async function configure(skill: Skill, enabled: boolean): Promise<void> {
  if (!window.confirm(t("skillConfigScope"))) return;
  await perform(async () => {
    const result = await request("/skills/configure", {
      ...scope.value,
      path: skill.path,
      enabled,
      confirmed: true,
    });
    await load(true);
    if (result.enabled !== enabled) issue.value = t("skillRestricted");
  });
}
function selected(skill: Skill): boolean {
  return prompt.value.skills.some((entry) => entry.path === skill.path);
}
function choose(skill: Skill): void {
  if (selected(skill))
    prompt.value.skills = prompt.value.skills.filter(
      (entry) => entry.path !== skill.path,
    );
  else if (prompt.value.skills.length < 8)
    prompt.value.skills = [
      ...prompt.value.skills,
      { name: skill.name, path: skill.path },
    ];
}
function scopeLabel(skill: Skill): string {
  return (
    scopes.value.find((entry) => entry.value === skill.scope)?.label ??
    skill.scope
  );
}
onMounted(() => perform(() => load()));
watch(skillRevision, () => perform(() => load()));
</script>
<template>
  <div class="space-y-3">
    <p class="text-sm text-muted">{{ t("skillsAvailable") }}</p>
    <div class="flex flex-wrap gap-2">
      <UInput
        v-model="search"
        icon="i-lucide-search"
        :placeholder="t('search')"
        class="min-w-0 flex-1"
      />
      <USelect
        v-model="origin"
        :items="scopes"
        :aria-label="t('skillSource')"
      />
      <UButton
        :loading="loading"
        icon="i-lucide-refresh-cw"
        color="neutral"
        variant="outline"
        :aria-label="t('refresh')"
        @click="perform(() => load(true))"
      />
    </div>
    <UProgress v-if="loading" :aria-label="t('loading')" />
    <UAlert v-if="issue" color="error" variant="soft" :title="issue" />
    <UAlert
      v-for="error in errors"
      :key="error.path"
      color="warning"
      variant="soft"
      :title="error.path"
      :description="error.message"
    />
    <p v-if="!loading && !visible.length" class="text-sm text-muted">
      {{ t("noSkills") }}
    </p>
    <UCard v-for="skill in visible" :key="skill.path">
      <div class="flex items-start gap-2 justify-between">
        <div class="min-w-0">
          <strong class="text-sm wrap-anywhere">{{
            skill.interface?.displayName || skill.name
          }}</strong>
          <div class="flex gap-2 mt-1">
            <UBadge color="neutral" variant="subtle">{{
              scopeLabel(skill)
            }}</UBadge><UBadge v-if="selected(skill)" variant="subtle">{{
              t("selectedSkill")
            }}</UBadge>
          </div>
        </div>
        <USwitch
          :model-value="skill.enabled"
          :disabled="loading"
          :aria-label="skill.name"
          @update:model-value="configure(skill, $event ?? false)"
        />
      </div>
      <p class="text-sm mt-2">
        {{
          skill.interface?.shortDescription ||
          skill.shortDescription ||
          skill.description
        }}
      </p>
      <details class="mt-2 text-sm">
        <summary class="cursor-pointer text-muted">
          {{ t("skillDetails") }}
        </summary>
        <p class="mt-2 whitespace-pre-wrap">{{ skill.description }}</p>
        <code class="text-xs wrap-anywhere">{{ skill.path }}</code>
        <p v-if="skill.pluginId" class="mt-1">{{ skill.pluginId }}</p>
        <ul v-if="skill.dependencies?.tools.length" class="mt-2 list-disc pl-4">
          <li v-for="(tool, index) in skill.dependencies.tools" :key="index">
            {{ tool.type }} · {{ tool.value
            }}<span v-if="tool.description"> · {{ tool.description }}</span>
          </li>
        </ul>
      </details>
      <UButton
        v-if="selectable"
        class="mt-3"
        size="sm"
        :disabled="
          !skill.enabled ||
          (!selected(skill) && prompt.skills.length >= 8) ||
          prompt.sending
        "
        :variant="selected(skill) ? 'soft' : 'outline'"
        @click="choose(skill)"
        >{{ t(selected(skill) ? "removeSkill" : "useSkill") }}</UButton
      >
    </UCard>
  </div>
</template>
