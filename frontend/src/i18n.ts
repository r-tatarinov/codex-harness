import { useStorage } from "@vueuse/core";
import { permissionMessages } from "./agent/permissionMessages";
import { orchestrationMessages } from "./agent/orchestration/messages";
import { mcpMessages } from "./agent/mcpMessages";
import { editorMessages } from "./editorMessages";

import { agentMessages } from "./agent/messages";
import { usageMessages } from "./usage/messages";
const messages = {
  ...permissionMessages,
  ...mcpMessages,
  ...orchestrationMessages,
  ...usageMessages,
  ...agentMessages,
  ...editorMessages,
  title: ["Title", "Название"],
  cancel: ["Cancel", "Отмена"],
  verifyApply: ["Check and apply", "Проверить и применить"],
  installPackages: ["Install dependencies", "Установить зависимости"],
  pendingChecks: [
    "Draft saved · Pending review",
    "Черновик сохранён · Ожидает проверки",
  ],
  pendingInfo: [
    "Current checks stay in effect until you apply the draft.",
    "До применения черновика действуют прежние проверки.",
  ],
  checkLanguages: ["Languages", "Языки"],
  languageDefaults: [
    "Check these languages when detected in a trusted project. Project overrides take priority.",
    "Проверять отмеченные языки, если они обнаружены в доверенном проекте. Настройки проекта имеют приоритет.",
  ],
  languageProject: [
    "Use automatic detection and global defaults or choose a setting for this project.",
    "По умолчанию действуют автоопределение и глобальные настройки. Изменения здесь относятся только к этому проекту.",
  ],
  languageDefault: ["Default", "Наследовать"],
  languageOn: ["Enable", "Включить"],
  languageOff: ["Disable", "Выключить"],
  resetLanguages: ["Reset languages", "Сбросить выбор языков"],
  noChecks: [
    "No checks apply to this project with the current selection.",
    "При таком выборе в этом проекте проверки не выполняются.",
  ],
  noLanguageTool: ["No analyzer selected", "Анализатор не выбран"],
  noActiveTools: [
    "Choose analyzers for the selected languages.",
    "Выберите анализаторы для отмеченных языков.",
  ],
  instant: [
    "Changes here take effect immediately.",
    "Изменения здесь применяются сразу.",
  ],
  save: ["Save", "Сохранить"],
  discard: ["Discard", "Отменить изменения"],
  apply: ["Apply changes", "Применить изменения"],
  restore: ["Restore defaults", "Вернуть стандартные настройки"],
  open: ["Open", "Открыть"],
  loading: ["Loading…", "Загрузка…"],
  enabled: ["Enabled", "Включено"],
  disabled: ["Disabled", "Выключено"],
  selected: ["Selected", "Выбрано"],
  recommended: ["Recommended", "Рекомендованный"],
  active: ["Active", "Активный"],
  available: ["Available", "Доступно"],
  missing: ["Missing", "Отсутствует"],
  status: ["Status", "Состояние"],
  refresh: ["Refresh", "Обновить"],
  settings: ["Settings", "Настройки"],
  back: ["Back", "Назад"],
  next: ["Next", "Далее"],
  retry: ["Retry", "Повторить"],
  search: ["Search", "Поиск"],
  installed: ["Installed", "Установлено"],
  dashboard: ["Dashboard", "Обзор"],
  workspace: ["Workspace", "Рабочее пространство"],
  findWorkspace: ["Search by project or path", "Поиск по названию или пути"],
  scope: ["Applies to", "Область действия"],
  autoStack: ["Detected per project", "Определяется для каждого проекта"],
  proposedTools: ["Suggested analyzers", "Предлагаемые анализаторы"],
  global: ["Global settings", "Глобальные настройки"],
  trustedScope: ["All trusted projects", "Все доверенные проекты"],
  globalHint: [
    "Select a project in the top bar to override these defaults.",
    "Для настройки отдельного проекта выберите его в верхней панели.",
  ],
  globalSetup: [
    "Set up automatic checks once for all trusted Codex projects.",
    "Настройте проверки один раз для всех доверенных проектов Codex.",
  ],
  globalTools: [
    "Choose tools for each detected stack. TypeScript uses tsc, Vue and Nuxt use vue-tsc. Harness checks for its shared tools first.",
    "Выберите инструменты для обнаруженных технологий. TypeScript использует tsc, Vue и Nuxt используют vue-tsc. Сначала Harness ищет инструменты в своём общем каталоге.",
  ],
  globalPreview: [
    "This updates your user configuration and Codex hooks. No project files or dependencies will change.",
    "Изменятся пользовательские настройки и хуки Codex. Файлы и зависимости проектов останутся без изменений.",
  ],
  enableGlobal: ["Review global setup", "Настроить глобально"],
  globalConsent: [
    "Enable automatic checks in all current and future trusted Codex projects",
    "Включить автоматические проверки во всех текущих и будущих доверенных проектах Codex",
  ],
  globalExecution: [
    "Local tools and configuration may execute project code. Review the hook definitions in /hooks.",
    "Локальные инструменты и конфигурации могут выполнять код проекта. Проверьте регистрации в /hooks.",
  ],
  noAutoTrust: [
    "Codex has no trust entry for this directory. Global checks are inactive here. Review project trust in Codex.",
    "Каталог не отмечен как доверенный в Codex. Глобальные проверки здесь не запускаются. Проверьте доверие к проекту в Codex.",
  ],
  inherited: ["Uses global settings", "Наследует общие настройки"],
  overrides: ["Project overrides", "Переопределения проекта"],
  standalone: ["Standalone configuration", "Отдельная конфигурация проекта"],
  standaloneHint: [
    "This project still uses its original settings. Review the changes to inherit global defaults and remove duplicate Harness hooks.",
    "Проект использует прежние настройки. Проверьте изменения для перехода на общие настройки и удаления дублирующих хуков Harness.",
  ],
  restoreGlobal: ["Use global settings", "Вернуть глобальные настройки"],
  overrideHint: [
    "Only differences are saved for this project. Other settings follow the global policy.",
    "Для этого проекта сохраняются только отличия. Остальные настройки наследуются из глобальной политики.",
  ],
  gates: ["Quality gates", "Проверки"],
  localPython: [
    "Python settings for this project",
    "Настройки Python для этого проекта",
  ],
  inheritPython: [
    "Use global Python settings?",
    "Вернуть глобальные настройки Python?",
  ],
  installation: ["Installation", "Установка"],
  analyzers: ["Analyzers", "Анализаторы"],
  rules: ["Rules", "Правила"],
  profiles: ["Profiles", "Профили"],
  hooks: ["Hooks", "Хуки"],
  diagnostics: ["Diagnostics", "Диагностика"],
  version: ["Version", "Версия"],
  preview: ["Preview", "Предпросмотр"],
  dependencies: ["Dependencies", "Зависимости"],
  project: ["Project", "Проект"],
  edit: ["Edit", "Изменить"],
  language: ["Language", "Язык"],
  profile: ["Profile", "Профиль"],
  configure: ["Configure", "Настроить"],
  review: ["Review changes", "Посмотреть изменения"],
  noResults: ["No results", "Ничего не найдено"],
  reset: ["Reset", "Сбросить"],
  globalWarning: [
    "These settings apply to Python checks across all projects for this user.",
    "Эти настройки действуют на проверки Python во всех проектах пользователя.",
  ],
  installApp: ["Install browser PWA", "Установить PWA через браузер"],
  desktopLauncher: ["Harness desktop launcher", "Системный ярлык Harness"],
  activationLabel: [
    "Start from the existing PWA icon",
    "Запуск через существующую иконку PWA",
  ],
  activationBody: [
    "A small local listener starts at login and launches the backend only when the PWA connects. No second icon is needed. Turning off the panel keeps activation available; disabling this setting takes effect after the panel stops.",
    "Небольшой локальный процесс запускается при входе в систему и включает backend только при обращении PWA. Вторая иконка не нужна. Выключение панели сохраняет активацию; отключение этой настройки вступает в силу после остановки панели.",
  ],
  installLauncher: ["Create Harness launcher", "Создать ярлык Harness"],
  removeLauncher: ["Remove Harness launcher", "Удалить ярлык Harness"],
  launcherBody: [
    "This optional separate launcher can be removed. The installed browser PWA starts the backend through local activation.",
    "Этот дополнительный ярлык можно удалить. Установленная браузером PWA запускает backend через локальную активацию.",
  ],
  stopPanel: ["Turn off panel", "Выключить панель"],
  stopPanelBody: [
    "Stop the panel backend for all open windows until the next PWA launch. Codex hooks and quality checks continue working.",
    "Остановить backend панели для всех открытых окон до следующего запуска PWA. Хуки Codex и проверки качества продолжат работать.",
  ],
  stopPanelUnsaved: [
    "Unsaved edits will be lost when you leave. Applied configuration and hooks remain in place.",
    "Несохранённые изменения будут потеряны при выходе. Применённые настройки и хуки сохранятся.",
  ],
  panelStopped: ["Panel is turned off", "Панель выключена"],
  panelStoppedBody: [
    "Codex hooks remain active. Open the installed PWA again to start the panel when local activation is enabled.",
    "Хуки Codex продолжают работать. Для повторного запуска откройте установленную PWA, если локальная активация включена.",
  ],
  requestFailed: ["Request failed", "Ошибка запроса"],
  requestTimedOut: [
    "The request timed out. An operation already started on the server may still be running; check its status before retrying.",
    "Время ожидания истекло. Запущенная на сервере операция может продолжаться; проверьте её состояние перед повтором.",
  ],
  configRecovery: [
    "Run diagnostics from the project directory. Check the configuration and retry.",
    "Запустите диагностику из каталога проекта. Проверьте конфигурацию и повторите попытку.",
  ],
  entryPoints: ["Entry points", "Точки входа"],
  package: ["Package", "Пакет"],
  qualityConfig: ["Quality config", "Настройки проверок"],
  stateStorage: ["State storage", "Хранилище состояния"],
  hookProtocol: ["Hook protocol", "Протокол хуков"],
  runtimeSmoke: ["Runtime smoke", "Проверка запуска"],
  projectPolicy: ["Project policy", "Политика проекта"],
  globalPolicy: ["Global policy", "Глобальная политика"],
  clientTrust: ["Trust", "Доверие клиента"],
  missingCommand: ["Not on PATH", "Команда не найдена в PATH"],
  discardAsk: ["Discard unsaved changes?", "Отменить несохранённые изменения?"],
  draftChanged: [
    "The draft changed. Preview it again.",
    "Черновик изменился. Обновите предпросмотр.",
  ],
  reconnecting: [
    "Reconnecting to Harness…",
    "Восстанавливаем соединение с Harness…",
  ],
  offline: ["Local server unavailable", "Локальный сервер недоступен"],
  offlineBody: [
    "Local activation is unavailable or disabled. Check the activation setting or start the panel with the fallback command. The app reconnects automatically.",
    "Локальная активация недоступна или отключена. Проверьте настройку активации или запустите панель резервной командой. Приложение подключится автоматически.",
  ],
  login: [
    "Local sign-in needs confirmation",
    "Нужно подтвердить локальный вход",
  ],
  loginBody: [
    "The OS could not verify this connection belongs to your user. Open the private Harness link in this browser profile. Reopening Harness provides a fresh link without restarting quality checks.",
    "ОС не смогла подтвердить владельца соединения. Откройте приватную ссылку Harness в этом профиле браузера. Повторный запуск Harness выдаёт новую ссылку без перезапуска проверок качества.",
  ],
  changed: ["Workspace changed", "Рабочее пространство изменилось"],
  changedBody: [
    "Another tab or a new server selected a different workspace. Reload to switch and discard this draft.",
    "В другой вкладке или на новом сервере выбрано другое рабочее пространство. При обновлении страницы черновик будет удалён.",
  ],
  update: ["An app update is ready", "Есть обновление приложения"],
  updateNow: ["Update and reload", "Обновить и перезапустить"],
  unsaved: ["Unsaved changes", "Есть изменения"],
  draft: ["Draft", "Черновик"],
  addOnSetup: ["Will be added", "Будет добавлен"],
  timeoutUpdate: ["Timeout update", "Обновление тайм-аута"],
  hookUpdates: ["Hook updates available", "Доступно обновление хуков"],
  hookUpdatesHint: [
    "After you confirm the plan, setup adds missing hooks and increases short timeouts.",
    "После подтверждения плана установщик добавит недостающие хуки и увеличит слишком короткие тайм-ауты.",
  ],
  hookProblem: ["Review conflicting hooks", "Проверьте конфликты хуков"],
  hookProblemHint: [
    "Check the affected registrations and their source files before applying changes.",
    "Перед применением изменений проверьте регистрации и файлы, в которых они заданы.",
  ],
  fixTimeout: [
    "Setup will increase the timeout to the minimum shown above when you apply the plan.",
    "При применении плана установщик увеличит тайм-аут до указанного выше минимума.",
  ],
  local: ["Local", "Локально"],
  skip: ["Skip to content", "Перейти к содержимому"],
  navigation: ["Navigation", "Навигация"],
  actions: ["Actions", "Действия"],
  configureProject: ["Configure project", "Настроить проект"],
  changeSetup: ["Edit configuration", "Изменить настройки"],
  runDoctor: ["Run diagnostics", "Запустить диагностику"],
  notConfigured: ["Not configured", "Не настроено"],
  setUpFirst: [
    "Choose your stack and analyzers, then review the configuration and hook changes.",
    "Выберите стек и анализаторы, затем проверьте настройки проекта и изменения хуков.",
  ],
  policy: ["Policy", "Политика"],
  digest: ["Policy digest", "Дайджест политики"],
  policyHint: [
    "Review the configuration and policy inputs before approving. Start a new Codex request after changing the policy.",
    "Перед подтверждением проверьте настройки и файлы политики. После изменения начните новый запрос в Codex.",
  ],
  dependenciesHint: [
    "Open Settings → Dependencies to check missing packages or select a package manager.",
    "Откройте «Настройки → Зависимости», чтобы проверить недостающие зависимости или выбрать пакетный менеджер.",
  ],
  isolated: ["Isolated check", "Изолированная проверка"],
  expectedTimeout: ["Minimum", "Минимум"],
  seconds: ["s", "с"],
  conflicts: ["Conflicts", "Конфликты"],
  running: ["Running checks…", "Идёт проверка…"],
  ready: ["Ready", "Готово"],
  trust: ["Client trust unconfirmed", "Доверие клиента не подтверждено"],
  trustHint: [
    "Restart Codex after changes. Review and approve registrations in /hooks. Only Codex can confirm that hooks run in your session.",
    "После изменений перезапустите Codex. Проверьте и подтвердите регистрации через /hooks. Только Codex может подтвердить выполнение хуков в сеансе.",
  ],
  registered: ["Registered", "Зарегистрировано"],
  hookRepair: ["Review registrations", "Проверить регистрации"],
  configuredCommand: ["Registered command", "Зарегистрированная команда"],
  expectedCommand: ["Expected command", "Ожидаемая команда"],
  noCommand: ["No matching registration", "Подходящая регистрация отсутствует"],
  UserPromptSubmit: [
    "Capture the request baseline and give Codex the KISS guidelines.",
    "Сохранить исходное состояние запроса и передать Codex рекомендации KISS.",
  ],
  PreToolUse: [
    "Capture files before a patch and enforce the retry limit.",
    "Сохранить файлы до правки и проверить лимит попыток.",
  ],
  PostToolUse: [
    "Check changed files for regressions.",
    "Проверить изменённые файлы на регрессии.",
  ],
  Stop: [
    "Compare the complete project with the request baseline.",
    "Сравнить весь проект с исходным состоянием запроса.",
  ],
  latest: ["Latest diagnostics", "Последняя диагностика"],
  noReport: [
    "No diagnostics in this session.",
    "В этом сеансе диагностика ещё не запускалась.",
  ],
  runDoctorHint: [
    "Check the installation, hooks, storage and dependencies. This may run code from the project and its local tools.",
    "Проверка установки, хуков, хранилища и зависимостей может запустить код проекта и его локальных инструментов.",
  ],
  globalDoctorHint: [
    "Check Harness, shared settings, user hooks and storage. Run selected shared frontend tools and hooks in temporary projects.",
    "Проверить Harness, общие настройки, пользовательские хуки и хранилище. Выбранные общие frontend-инструменты и хуки запускаются во временных проектах.",
  ],
  approveGlobalDoctor: [
    "Run the installed Harness tools for this diagnostic check.",
    "Разрешаю запуск установленных инструментов Harness для этой диагностики.",
  ],
  runFilesHint: [
    "Enter one project-relative file path per line. This runs local tools on the saved configuration without a baseline comparison.",
    "Введите по одному пути к файлу в каждой строке относительно проекта. Запускаются локальные инструменты с сохранёнными настройками без сравнения с исходным состоянием.",
  ],
  approveRun: [
    "I trust this project and allow its local tools to run for this check.",
    "Я доверяю проекту и разрешаю запуск его инструментов для этой проверки.",
  ],
  files: ["File paths", "Пути к файлам"],
  checkFiles: ["Check files", "Проверить файлы"],
  findings: ["Current findings", "Нарушения в файлах"],
  noFindings: ["No findings reported.", "Нарушения не обнаружены."],
  copy: ["Copy status report", "Скопировать сводку"],
  copied: [
    "Copied without paths or technical details",
    "Скопировано без путей и технических подробностей",
  ],
  copyFailed: ["Clipboard unavailable", "Буфер обмена недоступен"],
  doctorFail: [
    "Review failed checks and their details below. Run diagnostics again after fixing the reported issues.",
    "Изучите сообщения об ошибках ниже. После исправления повторите диагностику.",
  ],
  addProject: ["Add project", "Добавить проект"],
  openProjectChat: ["Add and open chat", "Добавить и открыть чат"],
  projectFolder: ["Project path", "Путь к проекту"],
  chooseFolder: ["Choose folder", "Выбрать папку"],
  addHint: [
    "Choose the project folder or paste its path. Adding it leaves project files and Codex trust unchanged.",
    "Выберите папку проекта или вставьте путь. Файлы проекта и доверие Codex не изменятся.",
  ],
  folderDialogUnavailable: [
    "The system dialog is unavailable. Enter the project path manually.",
    "Системное окно выбора недоступно. Укажите путь вручную.",
  ],
  folderAccess: [
    "Use the full path to a project root you own. Avoid symbolic links, the home directory and Codex data.",
    "Укажите полный путь к корню проекта, который принадлежит вам. Символические ссылки, домашний каталог и данные Codex выбрать нельзя.",
  ],
  localBrowser: [
    "Harness could not verify the local browser. Open the project on the machine running Harness.",
    "Harness не смог подтвердить локальный браузер. Откройте проект на компьютере, где запущен Harness.",
  ],
  interface: ["Interface", "Интерфейс"],
  theme: ["Theme", "Тема"],
  pwaHint: [
    "Install through the browser app menu. With local activation enabled, the PWA starts its backend automatically without a separate launcher.",
    "Установите PWA через меню приложений браузера. При включённой локальной активации она сама запускает backend, отдельный ярлык не нужен.",
  ],
  swReady: ["Offline shell available", "Автономная оболочка доступна"],
  swUnavailable: [
    "Offline shell unavailable",
    "Автономная оболочка недоступна",
  ],
  timeout: ["Timeout (seconds)", "Тайм-аут (секунды)"],
  fileTimeout: ["File timeout (seconds)", "Тайм-аут файлов (секунды)"],
  projectTimeout: ["Project timeout (seconds)", "Тайм-аут проекта (секунды)"],
  stopAttempts: ["Stop retry limit", "Лимит попыток Stop"],
  patchAttempts: ["File retry limit", "Лимит попыток для файлов"],
  exclusions: ["Exclude patterns", "Шаблоны исключений"],
  policyFiles: ["Additional policy files", "Дополнительные файлы политики"],
  addEntry: [
    "Press Enter after each entry",
    "Нажимайте Enter после каждой записи",
  ],
  pythonHint: [
    "Tool selection for this project takes precedence over global defaults.",
    "Выбор анализаторов проекта имеет приоритет перед глобальными значениями.",
  ],
  useProject: ["Use project configuration", "Использовать настройки проекта"],
  legacyEnabled: [
    "Enable for projects without a Harness configuration",
    "Включить в проектах без конфигурации Harness",
  ],
  globalPython: ["Global Python settings", "Глобальные настройки Python"],
  nuxtPermission: [
    "Allow the local Nuxt CLI to generate missing types during installation and future full checks. This may run project code.",
    "Разрешить локальному Nuxt CLI создавать отсутствующие типы при установке и последующих полных проверках. Будет возможен запуск кода проекта.",
  ],
  disable: ["Disable for this project", "Отключить для этого проекта"],
  restorePython: [
    "Reset global Python settings?",
    "Сбросить глобальные настройки Python?",
  ],
  restorePythonHint: [
    "This replaces Python rules and options in the draft. Review the diff before applying it to every project.",
    "Правила и параметры Python в черновике заменятся стандартными. Перед применением ко всем проектам проверьте изменения.",
  ],
} as const;

const browserLanguage = navigator.languages.find((language) =>
  /^(en|ru)\b/i.test(language),
);
export const locale = useStorage<"en" | "ru">(
  "harness-language",
  browserLanguage?.startsWith("ru") ? "ru" : "en",
  undefined,
  { writeDefaults: false },
);

export type Message = keyof typeof messages;
export function t(key: Message): string {
  return messages[key][locale.value === "ru" ? 1 : 0];
}
