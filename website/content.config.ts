import { resolve } from "node:path";
import { defineContentConfig, defineCollection, z } from "@nuxt/content";

const docs = (prefix: string) =>
  defineCollection({
    type: "page",
    source: [
      {
        cwd: resolve(import.meta.dirname, "../docs" + prefix),
        include: "*.md",
        prefix: prefix || "/",
      },
      ...(prefix
        ? []
        : [
            {
              cwd: resolve(import.meta.dirname, ".."),
              include: "GLOSSARY.md",
              prefix: "/",
            },
          ]),
    ],
    schema: z.object({ position: z.number(), icon: z.string() }),
  });
export default defineContentConfig({
  collections: {
    landing: defineCollection({ type: "page", source: "**/index.md" }),
    docs: docs(""),
    ru: docs("/ru"),
  },
});
