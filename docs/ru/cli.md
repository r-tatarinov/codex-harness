---
title: "Установка и команды CLI"
description: "Команды установки, общие и локальные настройки хуков, утверждение изменений и диагностика проекта."
position: 5
icon: i-lucide-terminal
---

# Установка и команды CLI

## Выберите режим

Для Python 3.12+ доступны базовая установка для автоматизации, дополнение `[init]` для меню и `[pwa]` для графического интерфейса. Запускайте команды в окружении, доступном Codex.

```sh
python -m pip install --upgrade "codex-harness[init,pwa]"
codex-harness init --global --dry-run
codex-harness init --global
```

Общая установка сохраняет настройки в `~/.codex/harness/config/global.toml` и добавляет пользовательские хуки. Проверки действуют для доверенных проектов в настройках Codex. Ближайшая запись о недоверенном каталоге важнее доверенного родителя. Harness не назначает доверие. Перезапустите Codex и проверьте `/hooks`.

## Один проект

```sh
codex-harness init --cwd /path/to/project
codex-harness init --cwd /path/to/project --non-interactive --dry-run
codex-harness init --cwd /path/to/project --non-interactive --yes \
  --languages python,javascript,typescript,vue \
  --analyzers ruff,flake8,eslint,prettier,vue-tsc --profile strict
```

Проверяйте план перед запуском с `--yes`. Стрелки перемещают курсор, пробел меняет выбор, Enter возвращает в меню. Ctrl+C отменяет правки текущего раздела. Только подтверждение **Preview and apply changes** записывает настройки. При повторном запуске сохраняются выбранные параметры и сторонние хуки. Для изменённых файлов создаются копии `.bak`.

После подтверждения `init` добавляет недостающие хуки без дубликатов. В целевом `hooks.json` он увеличивает короткий тайм-аут, только если в группе один корректный синхронный обработчик текущей установки Harness. Остальные поля и более длинные тайм-ауты сохраняются. Унаследованные хуки нельзя менять из проекта. Для пользовательских хуков запустите `init --global`. Вручную проверьте дубликаты, отключённые и асинхронные обработчики, команды из других окружений и короткие тайм-ауты в группах с несколькими обработчиками.

Перед настройкой проекта с собственными хуками поверх общих правил используйте `--dry-run`. Проверьте переход к наследованию и удаление точных дубликатов. В настройках с `inherit_global = true` списки заменяются целиком, а таблицы правил и лимитов — по ключам.

## Зависимости и инструкции

`--install-deps` разрешает установку отсутствующих зависимостей проекта. Менеджер выбирается по данным проекта. При конфликте задайте `--package-manager npm`, `pnpm` или `yarn`. Node.js и менеджер уже должны быть установлены. Yarn PnP не поддерживается.

`--prepare-nuxt` разрешает локальную подготовку типов при полных проверках и при инициализации без готовых типов. Отозвать разрешение можно через `--no-prepare-nuxt`. Файловые хуки и doctor не запускают подготовку.

Когда исходное состояние запроса в проекте с подтверждённой политикой готово, [UserPromptSubmit](https://learn.chatgpt.com/docs/hooks#userpromptsubmit) передаёт Codex рекомендации KISS, YAGNI и DRY из пакета. Перед удалением кода агенту предлагается проверить контракты и побочные эффекты. Например, копия коллекции может быть лишней перед сортировкой с возвратом новой коллекции и необходимой при сортировке на месте. Рекомендации помогают при самопроверке. Нарушения по-прежнему выявляют анализаторы.

Файл `AGENTS.md` не требуется. Harness оставляет файлы инструкций пользователя и проекта без изменений, включая блоки от прежних версий. Уберите из старых сценариев `--instructions install` и `--instructions remove`. Обе команды отклоняются до начала настройки. При пропуске или блокировке запроса рекомендации не передаются.

## Конфигурация проекта

Пример `.codex/harness.toml` для Vue и TypeScript.

```toml
schema_version = 1
profile = "strict"
languages = ["javascript", "typescript", "vue"]
analyzers = ["eslint", "prettier", "vue-tsc"]
prepare_nuxt = false
file_timeout = 30
project_timeout = 120
stop_attempts = 3

[limits]
"complexity" = 10
```

`exclude` принимает шаблоны fnmatch относительно проекта. Они не исключают файлы из графа компилятора. Укажите дополнительные импорты настроек в `policy_files`. Переопределения `rules` требуют Custom. Лимиты времени задаются на процесс анализатора.

## Настройки Python

Правила находятся в `~/.codex/harness/config/quality.toml`. Разделы `[tools.NAME]` принимают enabled, use_project_config, timeout_seconds, rules, limits и options согласно [шаблону](https://github.com/r-tatarinov/codex-harness/blob/master/src/codex_harness/defaults/quality.toml). Неизвестные параметры отклоняются. Лимит файловых попыток задаёт max_attempts в разделе verification. Устаревшие настройки мигрируют с резервной копией quality.toml.v0.bak. CODEX_HOME влияет на поиск хуков, а состояние Harness остаётся в ~/.codex/harness.

## Проверки и утверждение

```sh
codex-harness policy --cwd /path/to/project
codex-harness policy --cwd /path/to/project --approve DISPLAYED_DIGEST
codex-harness doctor --cwd /path/to/project --json
codex-harness-check src/example.ts src/Component.vue
codex-harness-ruff example.py
```

Подставляйте проверенную контрольную сумму. После утверждения начните новый запрос. Doctor возвращает 0 для PASS, 1 для FAIL и 2 для UNKNOWN. Проверка файлов принимает явные пути и возвращает 1 при обнаружении проблем или ошибке запуска, иначе 0. Прямая команда Ruff запускает только Ruff.

`codex-harness-pre-tool` принимает JSON для PreToolUse и UserPromptSubmit, `codex-harness-post-tool` — для PostToolUse и Stop. О диагностике читайте в [частых вопросах](faq.md), о режимах запуска — в [руководстве по панели](dashboard.md).
