---
title: "Анализаторы и профили"
description: "Выбор Python- и frontend-анализаторов, сравнение профилей и реальные числовые ограничения."
position: 4
icon: i-lucide-file-search
---

# Анализаторы и профили

Harness поставляет node-semver 7.8.6 для собственной проверки совместимости зависимостей. Проекту нужны только выбранные анализаторы и плагины. Объявлять `semver` ради Harness не требуется. Анализаторы могут включать собственные копии этой библиотеки в свои зависимости.

Полные списки правил, унаследованные параметры и отключённые конфликты доступны в файлах [Strict](https://github.com/r-tatarinov/codex-harness/blob/master/docs/quality/strict-rules.json), [Recommended](https://github.com/r-tatarinov/codex-harness/blob/master/docs/quality/recommended-rules.json) и [разделения по этапам](https://github.com/r-tatarinov/codex-harness/blob/master/docs/quality/split-rules.json).

## Python

По умолчанию работают Ruff и Flake8 с flake8-functions. Ruff отдельно проверяет C901, PLR0912, PLR0915 и PLR1702 с `--ignore-noqa`. Flake8 запускает CFQ001 с `--disable-noqa`. Обычные правила проверяются отдельно. По умолчанию Ruff дополнительно выбирает PLC0415, C414, SIM114 и RUF034.

Можно включить Pylint, Black и MyPy. Black проверяет форматирование без записи. Для Black допустима одна или несколько целевых версий Python, для Ruff — одна. Параметры передаются штатным инструментам. См. [настройки CLI](cli.md).

## JavaScript и TypeScript

ESLint использует @eslint/js и SonarJS. Для TypeScript добавляются typescript-eslint и проверка типов через tsc. В быстром режиме правила с типами отключены. Обязательные правила запускаются изолированно с `noInlineConfig: true`. В Strict запрещены директивы подавления TypeScript. Prettier учитывает конфигурацию проекта, EditorConfig и .prettierignore. Форматирование сравнивается как одно нарушение на файл.

## Vue 3 и Nuxt

Для компонентов используются eslint-plugin-vue и vue-tsc. Проверяются и шаблоны. Для Nuxt нужны сгенерированные типы. Подготовка через локальный CLI разрешается параметром `--prepare-nuxt`. Выберите один компилятор на проект.

## Профили

Strict сочетает рекомендованные правила JS, строгие типизированные и стилистические настройки TypeScript, Vue flat/recommended и правила сложности. Recommended следует рекомендациям инструментов и сохраняет настройки типизации проекта. Custom начинается со Strict и позволяет утвердить изменения правил.

| Профиль | JS файл / проект | TS файл / проект | Vue файл / проект |
| --- | ---: | ---: | ---: |
| Strict | 81 / 81 | 108 / 160 | 217 / 269 |
| Recommended | 63 / 63 | 68 / 91 | 173 / 196 |

## Числовые ограничения

| Python | Фронтенд | Лимит |
| --- | --- | ---: |
| Flake8 CFQ001 | max-lines-per-function | 80 |
| Ruff C901 | complexity | 10 |
| Ruff PLR0915 | max-statements | 50 |
| Ruff PLR1702 | max-depth | 4 |
| Ruff PLR0912 | Нет прямого соответствия | 12 для Python |
| — | sonarjs/cognitive-complexity | 15 |
| — | max-nested-callbacks | 3 |
| — | max-params / @typescript-eslint/max-params | 5 |

Метрики берутся из сообщений анализаторов. Алгоритмы разных языков могут отличаться. AST помогает определить символ. Перестановка анонимных функций может изменить их порядковые номера. Для известных сообщений SonarJS нормализуются ссылки на строки. Сравнение описано в [правилах регрессии](hooks.md).

## Компиляторы и версии

Для отдельного проекта действует `noEmit`, для графа ссылок — временный вывод деклараций. Всегда устанавливается `noCheck: false`. Strict и Custom включают строгие флаги установленного TypeScript, noUncheckedIndexedAccess, exactOptionalPropertyTypes, noImplicitReturns, noFallthroughCasesInSwitch и strictTemplates для Vue.

[Проверенные версии](https://github.com/r-tatarinov/codex-harness/blob/master/docs/analyzers.md#dependency-versions) используются при установке отсутствующих инструментов. Уже объявленные версии сохраняются. Зафиксируйте lock-файл и повторите doctor после изменения зависимостей. Совместимость Node.js определяется выбранными пакетами.

Обязательный проход ESLint использует включённые в Harness неизменённые конфигурации `@eslint/js` 10.0.1 recommended и `eslint-config-prettier` 10.2.0 с лицензиями MIT. Это ресурсы политики Harness: устанавливать их в проект ради этого прохода не требуется. Собственная конфигурация ESLint проекта может по-прежнему импортировать свои копии. ESLint, SonarJS, плагины TypeScript/Vue, компиляторы и Prettier остаются локальными инструментами проекта. Глобальная настройка не устанавливает их в проекты: перед использованием проверок откройте «Установка» для проекта и подтвердите недостающие зависимости. Отсутствующие пакеты сообщаются одним списком; peer-зависимости разрешаются из расположения объявившего их пакета, включая структуру pnpm.
