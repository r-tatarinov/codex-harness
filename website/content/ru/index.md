---
title: Codex Harness — ревью и проверка кода для Codex CLI
description: Находите новые нарушения в правках Codex, сравнивайте код и отслеживайте расход токенов. Локальная панель для Python, JavaScript, TypeScript, Vue и Nuxt.
---

::u-page-hero
---
orientation: horizontal
---
#top
:hero-background

#title
Проверяйте правки Codex

#description
Codex Harness находит в правках новые нарушения и просит агента их исправить. [Оркестрация моделей](/ru/dashboard/#оркестрация-моделей) позволяет выбрать, кто составляет план, пишет код и проводит ревью.

#body
  ```sh [venv (Python 3.12+)]
  pip install "codex-harness[pwa]"
  codex-harness init --global --pwa
  ```

#links
  :::u-button
  ---
  to: https://github.com/r-tatarinov/codex-harness/releases/latest
  icon: i-lucide-download
  size: lg
  ---
  Скачать установщик
  :::

  :::u-button
  ---
  to: /ru/getting-started/
  color: neutral
  variant: outline
  size: lg
  ---
  Быстрый старт
  :::

#default
:quality-demo
::

::u-page-section{class="border-y border-default bg-muted/40"}
---
ui:
  container: py-10 sm:py-12 lg:py-16 gap-8 sm:gap-10
---
#title
Рабочая среда Codex

#features
  :::u-page-feature
  ---
  as: li
  icon: i-lucide-shield-check
  ---
  #title
  Проверки качества

  #description
  Находите новые нарушения и рост сложности. Хуки продолжают работать и после закрытия панели.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-network
  to: /ru/dashboard/#оркестрация-моделей
  ---
  #title
  Оркестрация моделей

  #description
  В профиле Medium за написание кода отвечает Sol 6.1, за планирование и ревью — Astra 6.3.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-git-compare
  ---
  #title
  Чат и ревью кода

  #description
  Продолжайте диалоги из CLI и IDE. Сравнивайте версии файла и отправляйте агенту замечания к строкам и результаты проверок.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-sliders-horizontal
  ---
  #title
  Правила и память

  #description
  Задайте общие правила, уточните их для проекта и сохраните решения для следующих диалогов.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-chart-no-axes-combined
  ---
  #title
  Аналитика

  #description
  Сравните расход токенов по ролям, моделям, проектам и сессиям. Следите за остатком лимита в чате.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-activity
  ---
  #title
  Монитор ресурсов

  #description
  Проверьте нагрузку на процессор, расход памяти и место на диске. Просмотрите старые логи и кеши перед очисткой.
  :::

#links
  :::u-button
  ---
  color: neutral
  variant: subtle
  size: lg
  to: /ru/dashboard/
  trailingIcon: i-lucide-arrow-right
  ---
  Руководство по рабочей среде
  :::
::

::u-page-section{class="dark:bg-neutral-950"}
#title
Единые правила для всего проекта

#features
  :::u-page-feature
  ---
  as: li
  icon: i-lucide-file-code
  ---
  #title
  Python

  #description
  По умолчанию работают Ruff и Flake8. Можно подключить MyPy, Pylint и Black. Node.js для проверок Python не нужен.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-braces
  ---
  #title
  JavaScript

  #description
  ESLint и SonarJS проверяют код и сложность. Prettier проверяет форматирование без перезаписи файлов.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-file-type
  ---
  #title
  TypeScript

  #description
  typescript-eslint и tsc проверяют проект целиком. При каждой отдельной правке компилятор не запускается.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-panels-top-left
  ---
  #title
  Vue 3

  #description
  Проверяйте однофайловые компоненты через eslint-plugin-vue и находите ошибки типов в шаблонах через vue-tsc.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-layers
  ---
  #title
  Nuxt

  #description
  Используйте сгенерированные типы Nuxt. При необходимости явно разрешите локальную подготовку типов.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-monitor
  ---
  #title
  Локальная панель

  #description
  Смотрите изменения настроек, проверяйте хуки и запускайте диагностику в браузере. CLI и PWA используют общие правила.
  :::

#links
  :::u-button
  ---
  color: neutral
  variant: subtle
  size: lg
  to: /ru/analyzers/
  trailingIcon: i-lucide-arrow-right
  ---
  Поддерживаемые анализаторы
  :::
::

::u-page-section{class="dark:bg-neutral-950"}
#title
Что считается регрессией?

#description
По оценке Ruff сложность функции равна 12 при лимите 10. Снижение до 11 пройдёт проверку, рост до 13 вызовет замечание. Новый неиспользуемый импорт останется нарушением, даже если функция стала проще.

#links
  :::u-button
  ---
  color: neutral
  variant: subtle
  size: lg
  to: /ru/hooks/
  trailingIcon: i-lucide-arrow-right
  ---
  Как работают хуки
  :::
::

::u-page-section{class="dark:bg-gradient-to-b from-neutral-950 to-neutral-900"}
  :::u-page-c-t-a
  ---
  links:
    - label: Документация
      to: '/ru/getting-started/'
      trailingIcon: i-lucide-arrow-right
    - label: Частые вопросы
      to: '/ru/faq/'
      variant: subtle
      icon: i-lucide-book-open
  title: Нужно ли исправить все старые предупреждения?
  description: Нет. Начните с текущего состояния проекта. Просмотрите изменения настроек, подтвердите хуки в Codex и внесите первую правку.
  class: dark:bg-neutral-950
  ---
  :stars-bg
  :::
::
