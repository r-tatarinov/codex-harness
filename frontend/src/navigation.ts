export const pages = [
  {
    title: "dashboard",
    icon: "i-lucide-layout-dashboard",
    component: () => import("./pages/DashboardPage.vue"),
  },
  {
    title: "global",
    icon: "i-lucide-globe",
    component: () => import("./pages/GlobalPage.vue"),
  },
  {
    title: "projects",
    icon: "i-lucide-folders",
    component: () => import("./pages/ProjectsPage.vue"),
  },
  {
    title: "installation",
    icon: "i-lucide-package-plus",
    component: () => import("./pages/InstallationPage.vue"),
  },
  {
    title: "analyzers",
    icon: "i-lucide-scan-search",
    component: () => import("./pages/AnalyzersPage.vue"),
  },
  {
    title: "rules",
    icon: "i-lucide-list-checks",
    component: () => import("./pages/RulesPage.vue"),
  },
  {
    title: "profiles",
    icon: "i-lucide-layers",
    component: () => import("./pages/ProfilesPage.vue"),
  },
  {
    title: "hooks",
    icon: "i-lucide-workflow",
    component: () => import("./pages/HooksPage.vue"),
  },
  {
    title: "diagnostics",
    icon: "i-lucide-activity",
    component: () => import("./pages/DiagnosticsPage.vue"),
  },
  {
    title: "settings",
    icon: "i-lucide-settings-2",
    component: () => import("./pages/SettingsPage.vue"),
  },
] as const;

export function canOpenPage(name: unknown, projectSelected: boolean): boolean {
  return projectSelected || name === "global" || name === "projects";
}
