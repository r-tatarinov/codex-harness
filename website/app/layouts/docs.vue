<script setup lang="ts">
defineOptions({ name: "DocsLayout" });
import type { ContentNavigationItem } from "@nuxt/content";

const navigation = inject<Ref<ContentNavigationItem[]>>("navigation");
</script>

<template>
  <UContainer>
    <UPage>
      <template #left>
        <LazyUPageAside hydrate-on-visible>
          <UContentNavigation
            v-if="navigation"
            highlight
            :navigation="navigation"
          />
        </LazyUPageAside>
      </template>

      <slot />
    </UPage>
  </UContainer>
</template>
