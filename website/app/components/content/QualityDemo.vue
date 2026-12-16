<script setup lang="ts">
import demo from "~/demo.json";

const { locale } = useI18n();
const step = ref(0);
const tab = ref("quality");
const file = ref("shipping.py");
const ru = computed(() => locale.value === "ru");
const words = computed(() =>
  ru.value
    ? {
        demo: "Интерактивный пример",
        title: "Новые ошибки возвращаются агенту",
        note: "Синтетический проект. Результаты реальной проверки Ruff.",
        baseline: "Исходное состояние",
        changed: "Агент внёс правку",
        fixed: "Нарушение исправлено",
        edit: "Внести правку",
        fix: "Исправить",
        reset: "Начать заново",
        noChanges: "Изменений пока нет",
        quality: "Проверки",
        diff: "Изменения",
        code: "Код",
        old: "Уже было",
        new: "Новое",
        pass: "Новых нарушений нет",
        fail: "Harness просит исправить новое нарушение",
        passNote:
          "Исходное предупреждение остаётся. Оно не мешает продолжить работу.",
        failNote:
          "Правка остаётся на диске. Codex получает диагностику для исправления.",
      }
    : {
        demo: "Interactive demo",
        title: "New issues go back to the agent",
        note: "Synthetic project. Findings from a real Ruff check.",
        baseline: "Original state",
        changed: "The agent edited the code",
        fixed: "The issue is fixed",
        edit: "Make an edit",
        fix: "Fix the issue",
        reset: "Start again",
        noChanges: "No changes yet",
        quality: "Quality",
        diff: "Changes",
        code: "Code",
        old: "Existing",
        new: "New",
        pass: "No new issues",
        fail: "Harness asks the agent to fix the new issue",
        passNote: "The original warning remains. It does not prevent work.",
        failNote:
          "The edit stays on disk. Codex receives the diagnostic to fix.",
      },
);
function stateAt(index: number) {
  const value = demo.states[index];
  if (!value) throw new Error("Invalid demo state");
  return value;
}
const state = computed(() => stateAt(step.value));
const status = computed(
  () =>
    [words.value.baseline, words.value.changed, words.value.fixed][step.value],
);
const tabs = computed(() => [
  {
    label: words.value.quality,
    value: "quality",
    icon: "i-lucide-shield-check",
  },
  { label: words.value.diff, value: "diff", icon: "i-lucide-git-compare" },
  { label: words.value.code, value: "code", icon: "i-lucide-code" },
]);
const source = computed(() =>
  file.value === "catalog.py" ? demo.catalog : state.value.source,
);
const patch = computed(() =>
  state.value.diff.map((text) => {
    let kind = "";
    if (text.startsWith("+") && !text.startsWith("+++")) kind = "added";
    if (text.startsWith("-") && !text.startsWith("---")) kind = "removed";
    return { text, kind };
  }),
);
function reset(): void {
  step.value = 0;
  tab.value = "quality";
  file.value = "shipping.py";
}
function next(): void {
  if (step.value === demo.states.length - 1) {
    reset();
    return;
  }
  step.value++;
  file.value = "shipping.py";
}
</script>

<template>
  <section
    id="quality-demo"
    class="quality-demo min-w-0 overflow-hidden rounded-xl border border-default bg-default text-left"
    :aria-label="words.demo"
  >
    <div
      class="flex items-center justify-between gap-3 border-b border-default px-4 py-3"
    >
      <span class="flex items-center gap-2 text-sm font-medium"
        ><UIcon name="i-lucide-shield-check" class="size-4 text-primary" />Codex
        Harness</span
      >
      <UBadge color="neutral" variant="subtle">{{ words.demo }}</UBadge>
    </div>
    <div class="px-4 pt-4 sm:px-5">
      <h2 class="text-base font-semibold leading-6">{{ words.title }}</h2>
      <p class="mt-1 text-xs leading-5 text-muted">{{ words.note }}</p>
      <div class="my-4 flex flex-wrap items-center justify-between gap-2">
        <span class="text-sm text-muted" role="status" aria-live="polite">{{
          status
        }}</span>
        <span class="font-mono text-xs text-muted">{{ step + 1 }} / 3</span>
      </div>
      <UTabs
        v-model="tab"
        :items="tabs"
        :content="false"
        class="w-full"
        :ui="{
          list: 'w-full',
          trigger: 'px-2 gap-1 text-xs sm:text-sm',
          leadingIcon: 'hidden sm:block',
        }"
      />
    </div>
    <div class="min-h-72 px-4 py-4 sm:px-5">
      <div v-if="tab === 'quality'" class="space-y-3">
        <div
          :class="
            step === 1
              ? 'border-warning/35 bg-warning/5'
              : 'border-success/30 bg-success/5'
          "
          class="rounded-lg border p-3"
          role="status"
        >
          <p class="flex items-start gap-2 text-sm font-medium">
            <UIcon
              :name="
                step === 1 ? 'i-lucide-circle-alert' : 'i-lucide-circle-check'
              "
              :class="step === 1 ? 'text-warning' : 'text-success'"
              class="mt-0.5 size-4 shrink-0"
            />
            {{ step === 1 ? words.fail : words.pass }}
          </p>
          <p class="mt-2 text-xs leading-5 text-muted">
            {{ step === 1 ? words.failNote : words.passNote }}
          </p>
        </div>
        <button
          v-for="finding in state.findings"
          :key="finding.path"
          class="flex w-full items-start justify-between gap-3 rounded-lg border border-default p-3 text-left transition-colors hover:bg-elevated focus-visible:outline-2 focus-visible:outline-primary"
          @click="
            file = finding.path;
            tab = 'code';
          "
        >
          <span class="min-w-0">
            <span class="block break-all font-mono text-xs"
              >{{ finding.path }}:{{ finding.line }} · {{ finding.code }}</span
            >
            <span class="mt-1 block text-xs text-muted">{{
              finding.message
            }}</span>
          </span>
          <UBadge
            :color="finding.new ? 'warning' : 'neutral'"
            variant="subtle"
            class="shrink-0"
            >{{ finding.new ? words.new : words.old }}</UBadge
          >
        </button>
      </div>
      <div
        v-else-if="tab === 'diff'"
        class="overflow-x-auto rounded-lg bg-muted/40 py-3 font-mono text-xs leading-7"
      >
        <p v-if="!patch.length" class="px-3 text-muted">
          {{ words.noChanges }}
        </p>
        <div
          v-for="(line, index) in patch"
          :key="index"
          class="whitespace-pre px-3"
          :class="{
            'bg-success/10 text-success': line.kind === 'added',
            'bg-error/10 text-error': line.kind === 'removed',
          }"
        >
          {{ line.text }}
        </div>
      </div>
      <div v-else class="space-y-3">
        <div class="flex gap-2">
          <UButton
            v-for="filename in ['shipping.py', 'catalog.py']"
            :key="filename"
            :variant="file === filename ? 'soft' : 'ghost'"
            color="neutral"
            size="xs"
            class="font-mono"
            @click="file = filename"
            >{{ filename }}</UButton
          >
        </div>
        <div
          class="overflow-x-auto rounded-lg bg-muted/40 py-3 font-mono text-xs leading-7"
        >
          <div
            v-for="(line, index) in source.trimEnd().split('\n')"
            :key="index"
            class="flex whitespace-pre px-3"
          >
            <span
              aria-hidden="true"
              class="mr-4 w-4 shrink-0 select-none text-right text-dimmed"
              >{{ index + 1 }}</span><span>{{ line || " " }}</span>
          </div>
        </div>
      </div>
    </div>
    <div
      class="flex items-center justify-between gap-2 border-t border-default px-4 py-3 sm:px-5"
    >
      <UButton
        variant="ghost"
        color="neutral"
        size="sm"
        :disabled="step === 0"
        icon="i-lucide-rotate-ccw"
        @click="reset"
        >{{ words.reset }}</UButton
      >
      <UButton
        size="sm"
        :icon="step === 1 ? 'i-lucide-wrench' : 'i-lucide-play'"
        @click="next"
        >{{
          step === 0 ? words.edit : step === 1 ? words.fix : words.reset
        }}</UButton
      >
    </div>
  </section>
</template>
