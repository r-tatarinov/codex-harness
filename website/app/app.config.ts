export default defineAppConfig({
  ui: {
    contentNavigation: { slots: { linkTitle: "whitespace-normal" } },
    colors: { primary: "green", neutral: "zinc" },
    footer: {
      slots: { root: "border-t border-default", left: "text-sm text-muted" },
    },
  },
  repository: "https://github.com/r-tatarinov/codex-harness",
  pypi: "https://pypi.org/project/codex-harness/",
});
