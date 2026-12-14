export default defineAppConfig({
  ui: {
    prose: { codeIcon: { sh: "i-lucide-terminal" } },
    contentNavigation: { slots: { linkTitle: "whitespace-normal" } },
    colors: { primary: "green", neutral: "zinc" },
    footer: {
      slots: {
        root: "border-t border-default",
        left: "text-sm text-muted",
        right: "flex-wrap",
      },
    },
  },
  repository: "https://github.com/r-tatarinov/codex-harness",
  pypi: "https://pypi.org/project/codex-harness/",
  contact: "r.tatarinov@codex-harness.net",
});
