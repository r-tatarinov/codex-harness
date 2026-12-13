const pre = defineLazyHydrationComponent(
  "interaction",
  () => import("#ui/components/prose/Pre.vue"),
);
const section = defineLazyHydrationComponent(
  "visible",
  () => import("#ui/components/PageSection.vue"),
);

export const articleComponents = { pre };
export const landingComponents = {
  pre,
  a: "prose-a",
  "u-page-section": section,
};
