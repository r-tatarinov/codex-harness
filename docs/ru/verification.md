---
title: "Проверки и измерения"
description: "Команды проверки сборки, условия замеров хуков и статус пакета Debian."
position: 9
icon: i-lucide-clipboard-check
---

# Проверки и измерения

Workflow проверок вызывает поддерживаемые сценарии из `.github/scripts/`. Shell-файлы запускают сборку и анализаторы; Python-файлы содержат существующие smoke-сценарии API, хуков, desktop и установщика. Сценарии desktop и установщика используют общий компонент изолированного окружения. Запускайте их с установленным собранным wheel; `.github/scripts/api.sh` и `.github/scripts/hooks.sh` создают временные пользовательские каталоги. Эти сценарии не входят в исполняемый Python-пакет.

## Проверка дистрибутива

Используйте чистую копию репозитория и совместимый Node.js. CI использует ветку 24. Сначала соберите панель, чтобы в пакет вошли статические ресурсы.

```sh
cd frontend
npm ci
npm run build
npm run lint
npm run typecheck
npm run format:check
cd ..
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
```

Установите wheel в чистое окружение, затем проверьте дополнения init и pwa. Используйте временные HOME, CODEX_HOME и проект. Проверьте команды, предпросмотр, активацию четырёх событий и повторную доставку. Python-проверки работают без Node.js. Полная [процедура проверки](https://github.com/r-tatarinov/codex-harness/blob/master/docs/verification.md) содержит отдельный сценарий для модулей Node.js.

Системному установщику нужны wheel релиза и неизменённый wheel pip 26.3.1. Передайте их в `installers/build.py` через `--wheel` и `--pip-wheel` по [инструкции для сборки](../verification.md#desktop-installers). Проверьте новую установку и обновление без pip и `ensurepip` в целевом окружении. Убедитесь, что pip не установлен, панель доступна на прежнем порту и файлы проекта не изменились.

## Python

```sh
python -m ruff check checks hooks src installers .github/scripts
python -m ruff format --check checks hooks src installers .github/scripts
python -m black --check --target-version py312 checks hooks src installers .github/scripts
python -m mypy --check-untyped-defs --follow-untyped-imports -p codex_harness
```

MyPy проверяет установленный пакет с дополнениями. Соблюдайте [правила проекта](https://github.com/r-tatarinov/codex-harness/blob/master/AGENTS.md).

## Документация

Сайт использует [Nuxt UI Docs](https://github.com/nuxt-ui-templates/docs) по [лицензии MIT](https://github.com/r-tatarinov/codex-harness/blob/master/website/LICENSE). Запускайте команды из корня репозитория с Node.js 24.15 или новее в ветке 24. Сборка не требует установки Python-пакета.

```sh
cd website
npm ci
npm run lint
npm run format:check
npm run typecheck
npm run generate
```

Раздавайте содержимое `.output/public` из корня сайта (`/`), как на `codex-harness.net`. При сборке Nuxt подготавливает логотип, локальные шрифты и тексты лицензий. Исходные справочники находятся в `docs/` и `docs/ru/`. Для главных страниц используйте `website/content/`.

## Ранее выполненные проверки

В пакете находятся неизменённые исходники node-semver 7.8.6 и лицензия ISC в `checks/analyzers/frontend/vendor/semver`. Обновляйте их из зафиксированного пакета `frontend/node_modules/semver`, сохраняя `classes/`, `functions/`, `internal/`, `ranges/`, `index.js`, `package.json` и `LICENSE`. Debian-пакет использует вместо этой копии ссылку на системный пакет `node-semver`. Для Python-only проектов Node.js по-прежнему не требуется.

Для 0.3.0 проверяли Linux, Python 3.12–3.15, установку и интерфейс, проекты Python, JavaScript, TypeScript, Vue, Nuxt и смешанные проекты. В Chromium проверялись оба языка, мобильная вёрстка, автономная оболочка и восстановление соединения. Активацию хуков требуется подтвердить в Codex.

## Время работы хуков

Исторические [исходные измерения](https://github.com/r-tatarinov/codex-harness/blob/master/docs/quality/hook-benchmark.json) сделаны до последующих исправлений проверок проекта и снимков. Медианы в секундах по трём последовательным запускам включают старт интерпретатора, проверку политики, анализ, сохранение и сериализацию ответа.

| Проект | UserPromptSubmit | PreToolUse | PostToolUse | Stop |
| --- | ---: | ---: | ---: | ---: |
| 20 TS и 10 Vue | 7.916 | 3.191 | 3.394 | 8.180 |
| 200 TS и 100 Vue | 14.397 | 3.264 | 3.454 | 13.647 |
| Nuxt с подготовкой типов | 16.660 | 2.879 | 2.924 | 17.341 |

Все 36 вызовов завершились успешно. Кеш операционной системы не контролировался. Эти результаты не гарантируют производительность других версий или проектов. Под нагрузкой первый запуск Black или Pylint в большом проекте может превысить стандартные 120 секунд на анализатор. Проверьте, что `CHECK_UNAVAILABLE` позволяет продолжить работу без `PASS` и списания попыток. Подтверждённая другим анализатором регрессия должна блокировать завершение, а правки не должны подменять неполный baseline. Убедитесь, что ссылки на исходники пропускаются, ссылки вместо автоматически найденных конфигураций отклоняются, а импорты `policy_files` остаются внутри проекта.

## Debian

В репозитории есть файлы упаковки и [заявка Debian Mentors](https://mentors.debian.net/package/codex-harness/). Перед чистой сборкой проверьте зависимости, включая python3-flake8-functions. Локальная сборка, поиск спонсора и включение в архивы Debian и Ubuntu — отдельные этапы.
