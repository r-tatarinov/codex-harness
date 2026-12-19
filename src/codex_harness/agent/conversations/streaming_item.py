from dataclasses import dataclass, field
from io import StringIO

OUTPUT_LIMIT = 16384


@dataclass
class StreamingItem:
    item: dict
    text: StringIO = field(default_factory=StringIO, init=False)

    def append(self, delta: str) -> str:
        key = self.output_key
        remaining = max(
            0, OUTPUT_LIMIT - len(self.item.get(key, "")) - self.text.tell()
        )
        if len(delta) > remaining:
            self.item["deferred"] = True
        delta = delta[:remaining]
        self.text.write(delta)
        return delta

    def snapshot(self) -> dict:
        key = self.output_key
        return self.item | {key: self.item.get(key, "") + self.text.getvalue()}

    @property
    def output_key(self) -> str:
        return "aggregatedOutput" if self.item["type"] == "commandExecution" else "text"
