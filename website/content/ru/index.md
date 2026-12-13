---
title: Codex Harness — контроль качества кода в OpenAI Codex CLI
description: Отслеживайте новые нарушения и рост сложности кода на Python, JavaScript, TypeScript, Vue и Nuxt с помощью детерминированных хуков Codex.
---

::u-page-hero{class="dark:bg-gradient-to-b from-neutral-900 to-neutral-950"}
---
orientation: horizontal
---
#top
:hero-background

#title
Codex [Harness]{.text-primary}

#description
Контроль качества кода в OpenAI Codex CLI. Хуки находят новые нарушения и рост сложности в коде агента, позволяя работать с накопленным техническим долгом.

#links
  :::u-button
  ---
  to: /ru/getting-started/
  size: xl
  trailing-icon: i-lucide-arrow-right
  ---
  Начать
  :::

  :::u-button
  ---
  icon: i-simple-icons-github
  color: neutral
  variant: outline
  size: xl
  to: https://github.com/r-tatarinov/codex-harness
  target: _blank
  ---
  GitHub
  :::

#default
  :::prose-pre
  ---
  code: |
    python -m pip install \
      "codex-harness[init,pwa]"

    codex-harness init --global --pwa

    codex-harness doctor
  filename: install.sh
  icon: i-lucide-terminal
  ---

  ```sh
  python -m pip install \
    "codex-harness[init,pwa]"

  codex-harness init --global --pwa

  codex-harness doctor
  ```
  :::
::

::u-page-section{class="dark:bg-neutral-950"}
#title
Что считается регрессией?

#description
Ruff сообщает о C901 в функции price() со сложностью 12 при лимите 10. Снижение до 11 допустимо. Рост до 13 блокируется. Новый F401 в другом файле блокируется даже при улучшении price().

#features
  :::u-page-feature
  ---
  as: li
  icon: i-lucide-shield-check
  ---
  #title
  Детерминированные проверки

  #description
  Единые правила сравнивают результаты анализаторов до и после правки. Для решения не нужна вторая LLM.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-git-compare
  ---
  #title
  Исходное состояние запроса

  #description
  Хуки фиксируют исходные нарушения в начале запроса. При повторных проверках проект сравнивается с тем же состоянием.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-code-xml
  ---
  #title
  Работа с техническим долгом

  #description
  Можно постепенно упрощать сложную функцию. При этом новые нарушения в других местах не останутся незамеченными.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-workflow
  ---
  #title
  Хуки Codex CLI

  #description
  UserPromptSubmit → PreToolUse → PostToolUse → Stop. Проверяйте каждую правку и выявляйте ошибки в зависимом коде в конце запроса.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-message-square-code
  ---
  #title
  Обратная связь для агента

  #description
  Codex получает диагностику и может исправить код в пределах лимита попыток. PostToolUse сохраняет внесённые изменения.
  :::

  :::u-page-feature
  ---
  as: li
  icon: i-lucide-sliders-horizontal
  ---
  #title
  Профили качества

  #description
  Выберите Strict, Recommended или Custom для фронтенда. Настройте правила Python отдельно и меняйте общие лимиты для конкретного проекта.
  :::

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
Проверьте настройки перед применением

#description
Команда codex-harness ui открывает общие настройки и параметры проектов. Хуки продолжают работать после закрытия панели.

#default
:dashboard-shot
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
