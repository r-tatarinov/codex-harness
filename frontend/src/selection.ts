import { computed } from "vue";
import { state } from "./app";
import { t } from "./i18n";
import type { Analyzer, Language, Catalog } from "./types";

export const technologies = computed(
  () =>
    [
      {
        value: "python",
        icon: "simple-icons:python",
        description: t("wPython"),
      },
      {
        value: "javascript",
        icon: "simple-icons:javascript",
        description: t("wJavascript"),
      },
      {
        value: "typescript",
        icon: "simple-icons:typescript",
        description: t("wTypescript"),
      },
      { value: "vue", icon: "simple-icons:vuedotjs", description: t("wVue") },
      { value: "nuxt", icon: "simple-icons:nuxt", description: t("wNuxt") },
    ] as const,
);

export const technologyFilters = computed(() => [
  { value: "all", label: t("wAllTechnologies") },
  ...technologies.value.map(({ value, icon }) => ({
    value,
    icon,
    label: t(value),
  })),
]);

function enabledTools(catalog: Catalog, names: string[]): Analyzer[] {
  return catalog.analyzers.filter(
    (tool) => tool.applicable && names.includes(tool.id),
  );
}
export const selected = computed(() =>
  enabledTools(state.catalog, state.draft.settings.analyzers),
);
export const appliedTools = computed(() =>
  enabledTools(state.savedCatalog, state.project.draft.settings.analyzers),
);

export function stackNames(languages: Language[]): string {
  return languages.map((language) => t(language)).join(", ");
}

const purposes: Record<string, Parameters<typeof t>[0]> = {
  ruff: "wRuff",
  flake8: "wFlake8",
  pylint: "wPylint",
  black: "wBlack",
  mypy: "wMypy",
  eslint: "wEslint",
  prettier: "wPrettier",
  tsc: "wTsc",
  "vue-tsc": "wVueTsc",
};

export function purpose(tool: Analyzer): string {
  const key = purposes[tool.id];
  return key ? t(key) : tool.name;
}
