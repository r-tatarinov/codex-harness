import json

from .configuration_error import ConfigurationError


class ConfigurationWriter:
    def dump(self, values: dict) -> str:
        version = values["schema_version"]
        return f"schema_version = {version}\n\n" + self.sections(values)

    def project(self, values: dict) -> str:
        tables = ("rules", "limits")
        lines = ["schema_version = 1"]
        lines.extend(
            (
                f"{key} = {self.encode(value)}"
                for key, value in values.items()
                if key not in tables and key != "python"
            )
        )
        for key in tables:
            if key not in values:
                continue
            lines.extend(("", f"[{key}]"))
            lines.extend(
                (
                    f"{json.dumps(name)} = {self.encode(value)}"
                    for name, value in values[key].items()
                )
            )
        if "python" in values:
            lines.extend(
                (
                    "",
                    self.sections(values["python"], "python.").rstrip(),
                )
            )
        return "\n".join(lines) + "\n"

    def sections(self, values: dict, prefix: str = "") -> str:
        sections = []
        if "verification" in values:
            sections.append(("verification", values["verification"]))
        for name, tool in values.get("tools", {}).items():
            direct = {
                key: value for key, value in tool.items() if not isinstance(value, dict)
            }
            if direct:
                sections.append((f"tools.{name}", direct))
            sections.extend(
                (
                    (f"tools.{name}.{key}", value)
                    for key, value in tool.items()
                    if isinstance(value, dict)
                )
            )
        lines = []
        for section, fields in sections:
            lines.append(f"[{prefix}{section}]")
            lines.extend(
                (f"{key} = {self.encode(value)}" for key, value in fields.items())
            )
            lines.append("")
        return "\n".join(lines)

    def encode(self, value: object) -> str:
        if type(value) in (bool, int, str):
            return json.dumps(value, ensure_ascii=False)
        if isinstance(value, list):
            return "[" + ", ".join(self.encode(item) for item in value) + "]"
        if isinstance(value, dict):
            entries = (
                f"{json.dumps(key)} = {self.encode(item)}"
                for key, item in value.items()
            )
            return "{ " + ", ".join(entries) + " }"
        raise ConfigurationError(f"cannot migrate TOML value {value!r}")
