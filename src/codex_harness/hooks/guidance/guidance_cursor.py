from dataclasses import dataclass


@dataclass(frozen=True)
class GuidanceCursor:
    device: int
    inode: int
    offset: int
    anchor: str
    present: bool

    @classmethod
    def parse(cls, raw: object) -> "GuidanceCursor":
        if not isinstance(raw, dict):
            raise TypeError("Invalid guidance cursor")
        for key in ("device", "inode", "offset"):
            if type(raw.get(key)) is not int or raw[key] < 0:
                raise ValueError("Invalid guidance cursor position")
        if (
            not isinstance(raw.get("anchor"), str)
            or type(raw.get("present")) is not bool
        ):
            raise ValueError("Invalid guidance cursor content")
        return cls(
            raw["device"], raw["inode"], raw["offset"], raw["anchor"], raw["present"]
        )
