<script setup lang="ts">
const { repository, pypi } = useAppConfig();
const { locale } = useI18n();
</script>
<template>
  <UFooter>
    <template #left>© 2026 Roman Tatarinov · Apache-2.0</template>
    <template #right>
      <UButton :to="pypi" color="neutral" variant="ghost">PyPI</UButton>
      <UButton :to="repository + '/releases'" color="neutral" variant="ghost">{{
        locale === "ru" ? "Релизы" : "Releases"
      }}</UButton>
      <UButton
        :to="repository"
        color="neutral"
        variant="ghost"
        icon="i-simple-icons-github"
        aria-label="GitHub"
      />
    </template>
  </UFooter>
</template>
