from dataclasses import dataclass
from typing import ClassVar

@dataclass
class StationData:
    battery_pct: int | None = None
    remain_time: int | None = None
    remain_charging_time: int | None = None

    total_input_power: int | float | None = None
    total_output_power: int | float | None = None
    ac_input: int | float | None = None
    dc_input: int | float | None = None

    temperature: int | float | None = None

    ac_switch: bool | None = None
    usb_switch: bool | None = None
    dc_switch: bool | None = None

    TAG_MAP: ClassVar[dict[int, str]] = {
        1: "battery_pct",
        2: "remain_time",
        3: "remain_charging_time",
        4: "total_input_power",
        5: "total_output_power",
        11: "ac_input",
        12: "dc_input",
        14: "temperature",
        43: "ac_switch",
        44: "usb_switch",
        46: "dc_switch"
    }

    def update(self, fields: dict[int, object]) -> dict[str, object]:
        changes = {}
        for tag, value in fields.items():
            field_name = self.TAG_MAP.get(tag)

            if field_name is not None:
                old_value = getattr(self, field_name)

                if old_value != value:
                    setattr(self, field_name, value)
                    changes[field_name] = value

        return changes