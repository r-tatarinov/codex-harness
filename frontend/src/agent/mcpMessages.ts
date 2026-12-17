export const mcpMessages = {
  mcpDelete: ["Delete", "Удалить"],
  mcpAuto: ["Follow Codex rules", "По правилам Codex"],
  mcpPrompt: ["Always request approval", "Всегда запрашивать"],
  mcpWrites: ["Request for changes", "Запрашивать для изменений"],
  mcpApprove: ["Allow without asking", "Разрешать без запроса"],
  mcpApproveWarning: [
    "Allow without asking covers all operations exposed by this tool, including writes if it supports them.",
    "Разрешение без запроса распространяется на все операции этого инструмента, включая запись, если она поддерживается.",
  ],
  mcpTitle: ["MCP", "MCP"],
  modelUnavailable: [
    "The saved model is unavailable. Select a model to continue.",
    "Сохранённая модель недоступна. Выберите модель для продолжения.",
  ],
  modelRerouted: [
    "Codex changed the model for this turn",
    "Codex изменил модель этого хода",
  ],
  mcpAdd: ["Add server", "Добавить сервер"],
  mcpName: ["Server name", "Имя сервера"],
  mcpTransport: ["Transport", "Подключение"],
  mcpCommand: ["Command", "Команда"],
  mcpArgs: ["Arguments (JSON array)", "Аргументы (массив JSON)"],
  mcpUrl: ["HTTP URL", "HTTP URL"],
  mcpOptions: ["Options (JSON)", "Параметры (JSON)"],
  mcpInspect: [
    "Inspect connections and tools",
    "Посмотреть подключения и инструменты",
  ],
  mcpReload: ["Connect / reload", "Подключить / перечитать"],
  mcpReloadConfirm: [
    "Reload MCP connections? Codex may start configured commands and connect to remote servers. Running turns keep their current settings.",
    "Перечитать MCP-подключения? Codex может запустить настроенные команды и подключиться к удалённым серверам. Текущие ходы сохранят свои настройки.",
  ],
  mcpQueued: [
    "Codex queued the connection refresh.",
    "Codex поставил обновление подключений в очередь.",
  ],
  mcpLogin: ["Sign in", "Войти"],
  mcpLogout: ["Sign out", "Выйти"],
  mcpLogoutConfirm: [
    "Sign out this MCP server in Codex? Other CLI, IDE and Harness sessions may lose access.",
    "Выйти из этого MCP-сервера в Codex? Другие сессии CLI, IDE и Harness могут потерять доступ.",
  ],
  mcpAuthorize: ["Continue sign-in", "Продолжить вход"],
  mcpDeleteConfirm: [
    "Remove this server from the selected configuration?",
    "Удалить сервер из выбранной конфигурации?",
  ],
  mcpLocal: ["This scope", "В этой области"],
  mcpInherited: ["Inherited from Codex", "Наследуется от Codex"],
  mcpPlugin: ["Plugin / connected app", "Плагин / подключённое приложение"],
  mcpEmpty: [
    "No servers in this configuration. Inspect connections for plugin and app servers.",
    "В этой конфигурации серверов нет. Посмотрите подключения плагинов и приложений.",
  ],
  mcpChatScope: [
    "Changes affect only this chat from its next turn.",
    "Изменения действуют только в этом чате со следующего хода.",
  ],
  mcpConfigScope: [
    "Changes also apply to Codex CLI and IDE. Saving does not start a server; use Connect / reload separately.",
    "Изменения действуют также в Codex CLI и IDE. Сохранение не запускает сервер; для подключения нажмите «Подключить / перечитать».",
  ],
  mcpNewChat: [
    "The selection will be applied when you send the first message.",
    "Выбор применится при отправке первого сообщения.",
  ],
  mcpProtected: [
    "Stored secrets are hidden and retained unless explicitly replaced. Use env_vars, env_http_headers or bearer_token_env_var to reference environment variables.",
    "Сохранённые секреты скрыты и сохраняются, пока вы явно их не замените. Для ссылок на переменные окружения используйте env_vars, env_http_headers или bearer_token_env_var.",
  ],
  mcpTools: ["Tools", "Инструменты"],
  mcpOptionsHint: [
    "Supported options include timeouts, env_vars, env, http_headers, OAuth, enabled_tools, disabled_tools and tools.<name>.approval_mode (auto, prompt, writes, approve).",
    "Доступны тайм-ауты, env_vars, env, http_headers, OAuth, enabled_tools, disabled_tools и tools.<name>.approval_mode (auto, prompt, writes, approve).",
  ],
  mcpChatOptionsHint: [
    "Chat overrides support enabled, enabled_tools, disabled_tools, default_tools_approval_mode and tools. Connection details belong in global or workspace settings.",
    "В чате можно переопределить enabled, enabled_tools, disabled_tools, default_tools_approval_mode и tools. Параметры подключения задаются глобально или в Workspace.",
  ],
  mcpNever: [
    "This chat rejects approval requests. Tools requiring confirmation may be blocked even when their server is connected. Review Codex permissions or the specific tool policy.",
    "В этом чате запросы подтверждения отклоняются. Инструменты с обязательным подтверждением могут блокироваться даже при рабочем подключении. Проверьте разрешения Codex или политику конкретного инструмента.",
  ],
  mcpJsonObject: [
    "Options must be a JSON object.",
    "Параметры должны быть объектом JSON.",
  ],
  mcpNativePolicy: [
    "Connection settings are provided by Codex. Manage this server through its plugin or app settings.",
    "Настройки подключения предоставляет Codex. Управление сервером доступно в настройках его плагина или приложения.",
  ],
} as const;
