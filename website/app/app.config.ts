export default defineAppConfig({
  ui: {
    prose: {
      code: { base: "wrap-anywhere" },
      codeIcon: { venv: "i-lucide-terminal" },
    },
    contentNavigation: { slots: { linkTitle: "whitespace-normal" } },
    colors: { primary: "green", neutral: "zinc" },
    pageHero: {
      slots: {
        container:
          "py-10 sm:py-14 lg:py-20 gap-8 sm:gap-12 lg:grid-cols-1 xl:grid-cols-[5fr_7fr]",
        wrapper: "min-w-0",
        title: "text-balance text-4xl sm:text-5xl xl:text-6xl",
        description: "sm:text-lg/7",
        body: "mt-6 max-sm:[&_pre]:text-xs max-sm:[&_pre]:px-3",
        footer: "mt-6",
        links: "gap-2 sm:gap-3",
      },
    },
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
