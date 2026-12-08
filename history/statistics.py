from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import pairwise

from history.store import MAX_SAMPLE_GAP, Sample


@dataclass(frozen=True, slots=True)
class Interval:
    left: Sample
    right: Sample
    start: float
    end: float

    @property
    def seconds(self) -> float:
        return self.end - self.start

    def average(self, field: str) -> float | None:
        low, high = getattr(self.left, field), getattr(self.right, field)
        if low is None or high is None:
            return None
        midpoint = self.start + self.seconds / 2
        fraction = (midpoint - self.left.timestamp) / (self.right.timestamp - self.left.timestamp)
        return low + (high - low) * fraction

    def mode(self) -> str | None:
        if self.left.battery is not None and self.right.battery is not None:
            change = self.right.battery - self.left.battery
            if change > 0:
                return "charging"
            if change < 0:
                return "discharging"
        incoming, outgoing = self.average("input_w"), self.average("output_w")
        if incoming is None or outgoing is None:
            return None
        net = incoming - outgoing
        if net > 5:
            return "charging"
        if net < -5:
            return "discharging"
        return "idle"


def usable_pair(left: Sample, right: Sample) -> bool:
    return (
        left.session == right.session
        and 0 < right.timestamp - left.timestamp <= MAX_SAMPLE_GAP
    )


def intervals(
    samples: Sequence[Sample], start: float, end: float
) -> Iterator[Interval]:
    for left, right in pairwise(samples):
        clipped_start = max(start, left.timestamp)
        clipped_end = min(end, right.timestamp)
        if clipped_start < clipped_end and usable_pair(left, right):
            yield Interval(left, right, clipped_start, clipped_end)


@dataclass(frozen=True, slots=True)
class Statistics:
    input_average: float | None
    output_average: float | None
    output_peak: float | None
    input_wh: float | None
    output_wh: float | None
    battery_change: float | None
    charging_seconds: float | None
    discharging_seconds: float | None
    max_temperature: float | None


def summarize(samples: Sequence[Sample], start: float, end: float) -> Statistics:
    input_ws = output_ws = input_time = output_time = 0.0
    charging = discharging = 0.0
    mode_observed = False
    for interval in intervals(samples, start, end):
        incoming, outgoing = interval.average("input_w"), interval.average("output_w")
        if incoming is not None:
            input_time += interval.seconds
            input_ws += interval.seconds * incoming
        if outgoing is not None:
            output_time += interval.seconds
            output_ws += interval.seconds * outgoing
        mode = interval.mode()
        if mode == "charging":
            charging += interval.seconds
        elif mode == "discharging":
            discharging += interval.seconds
        mode_observed |= mode is not None

    visible = [sample for sample in samples if start <= sample.timestamp <= end]
    battery = [sample.battery for sample in visible if sample.battery is not None]
    return Statistics(
        input_average=input_ws / input_time if input_time else None,
        output_average=output_ws / output_time if output_time else None,
        output_peak=max((s.output_w for s in visible if s.output_w is not None), default=None),
        input_wh=input_ws / 3600 if input_time else None,
        output_wh=output_ws / 3600 if output_time else None,
        battery_change=battery[-1] - battery[0] if len(battery) >= 2 else None,
        charging_seconds=charging if mode_observed else None,
        discharging_seconds=discharging if mode_observed else None,
        max_temperature=max(
            (s.temperature for s in visible if s.temperature is not None), default=None
        ),
    )
