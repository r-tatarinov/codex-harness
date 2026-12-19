import json
from urllib.parse import urlsplit, urlunsplit

import tomlkit

from codex_harness.agent.configuration.codex_document import CodexDocument

from .mcp_target import McpTarget
from .mcp_values import McpValues


class McpDocument(CodexDocument):
    def render(
        self, previous: str, target: McpTarget, values: McpValues, action: str
    ) -> str:
        document = tomlkit.parse(previous)
        container = document
        for key in target.path[:-1]:
            container = container.setdefault(key, tomlkit.table())
        if action in {"delete", "inherit"}:
            container.pop(target.path[-1], None)
        else:
            table = container.setdefault(target.path[-1], tomlkit.table())
            changes = values.model_dump(exclude_unset=True)
            if changes.get("command"):
                table.pop("url", None)
            if changes.get("url"):
                for key in ("command", "args", "cwd", "env", "env_vars"):
                    table.pop(key, None)
            self.patch(table, changes)
        return tomlkit.dumps(document)

    def targets(self, config: dict) -> list[McpTarget]:
        result = [McpTarget(name=name) for name in config.get("mcp_servers") or {}]
        for owner, plugin in (config.get("plugins") or {}).items():
            result.extend(
                McpTarget(kind="plugin", owner=owner, name=name)
                for name in plugin.get("mcp_servers") or {}
            )
        result.extend(
            McpTarget(kind="app", name=name) for name in config.get("apps") or {}
        )
        return result

    def overrides(self, values: dict, prefix: list[str]) -> dict:
        result: dict = {}
        target = result
        for key in prefix:
            target = target.setdefault(key, {})
        self.patch(target, values)
        return result

    def patch(self, target: dict, changes: dict) -> None:
        for key, value in changes.items():
            if value is None:
                target.pop(key, None)
            elif isinstance(value, dict):
                self.patch(target.setdefault(key, {}), value)
            else:
                target[key] = value

    def diff(self, previous: str, proposed: str, target: McpTarget) -> str:
        old, new = (
            self.entry(tomlkit.parse(text).unwrap(), target)
            for text in (previous, proposed)
        )
        changed = sorted(
            key for key in old.keys() | new.keys() if old.get(key) != new.get(key)
        )
        return json.dumps(
            {
                "target": target.model_dump(),
                "changed_fields": changed,
                "before": self.public(old),
                "after": self.public(new),
            },
            ensure_ascii=False,
            indent=2,
        )

    def entry(self, config: dict, target: McpTarget) -> dict:
        value = config
        for key in target.path:
            value = value.get(key) or {}
        return value

    def public(self, values: dict) -> dict:
        settings = {
            key: value
            for key, value in values.items()
            if key in McpValues.model_fields
            and key not in {"env", "http_headers", "oauth"}
        }
        protected = {
            key: list(values[key]) for key in ("env", "http_headers") if values.get(key)
        }
        oauth = values.get("oauth") or {}
        if oauth:
            settings["oauth"] = {
                key: value for key, value in oauth.items() if key != "client_secret"
            }
            if oauth.get("client_secret"):
                protected["oauth"] = ["client_secret"]
        if settings.get("url"):
            url = urlsplit(settings["url"])
            if url.username or url.password or url.query or url.fragment:
                settings["url"] = urlunsplit(
                    (url.scheme, url.netloc.rsplit("@", 1)[-1], url.path, "", "")
                )
                protected["url"] = ["credentials_or_query"]
        return {"settings": settings, "protected": protected}
