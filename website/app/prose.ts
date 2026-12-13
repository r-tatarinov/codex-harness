const pre = defineLazyHydrationComponent(
  "interaction",
  () => import("#ui/components/prose/Pre.vue"),
);
const section = defineLazyHydrationComponent(
  "visible",
  () => import("#ui/components/PageSection.vue"),
);
const img = defineLazyHydrationComponent(
  "interaction",
  () => import("#ui/components/prose/Img.vue"),
);

export const articleComponents = { pre, img };
export const landingComponents = {
  pre,
  a: "prose-a",
  "u-page-section": section,
};
