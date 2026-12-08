from collections.abc import Callable
from dataclasses import dataclass
from queue import Empty, Full, Queue


OUTPUT_TAGS = {"ac_switch": 43, "usb_switch": 44, "dc_switch": 46}
FRESHNESS_SECONDS = 30
REQUEST_MAX_AGE = 5
CONFIRM_TIMEOUT = 10
WRITE_COOLDOWN = 1.0
OutputResult = Callable[[int, str], None]


@dataclass(frozen=True, slots=True)
class OutputRequest:
    request_id: int
    field: str
    expected: bool
    created_at: float
    ac_off_confirmed: bool = False


class OutputControl:
    """Queue GUI intents and validate them in the station's socket thread."""

    def __init__(self):
        self._queue: Queue[OutputRequest] = Queue(maxsize=1)
        self._observed: dict[str, tuple[bool, float]] = {}
        self._session_started = float("inf")
        self._pending: tuple[OutputRequest, float] | None = None
        self._last_send: float | None = None

    def submit(self, request: OutputRequest) -> bool:
        try:
            self._queue.put_nowait(request)
        except Full:
            return False
        return True

    def start_session(self, now: float) -> None:
        self._session_started = now

    def end_session(self, result: OutputResult) -> None:
        self._session_started = float("inf")
        self._observed.clear()
        if self._pending is not None:
            request, _ = self._pending
            self._pending = None
            result(request.request_id, "Connection lost before confirmation. Check the station.")
        try:
            request = self._queue.get_nowait()
        except Empty:
            return
        result(request.request_id, "Connection closed before the command was sent.")

    def observe(self, fields: dict[str, object], now: float, result: OutputResult) -> None:
        for field in OUTPUT_TAGS:
            value = fields.get(field)
            if type(value) is bool:
                self._observed[field] = value, now

        self._expire(now, result)
        if self._pending is None:
            return
        request, _ = self._pending
        if fields.get(request.field) is (not request.expected):
            self._pending = None
            result(request.request_id, "")

    def service(
        self, now: float, send: Callable[[int, bool], None], result: OutputResult
    ) -> None:
        self._expire(now, result)
        if self._pending is not None:
            return
        try:
            request = self._queue.get_nowait()
        except Empty:
            return

        reason = self._rejection_reason(request, now)
        if reason:
            result(request.request_id, reason)
            return

        self._pending = request, now + CONFIRM_TIMEOUT
        self._last_send = now
        send(OUTPUT_TAGS[request.field], not request.expected)

    def _expire(self, now: float, result: OutputResult) -> None:
        if self._pending is not None and now >= self._pending[1]:
            request, _ = self._pending
            self._pending = None
            result(request.request_id, "The station did not confirm the change. Check its state.")

    def _rejection_reason(self, request: OutputRequest, now: float) -> str:
        if request.field not in OUTPUT_TAGS or type(request.expected) is not bool:
            return "Invalid output command."
        if not (self._session_started <= request.created_at <= now <= request.created_at + REQUEST_MAX_AGE):
            return "The connection changed or the request expired. Try again."
        if self._last_send is not None and now - self._last_send < WRITE_COOLDOWN:
            return "Wait briefly before sending another output change."
        observed = self._observed.get(request.field)
        if observed is None or now - observed[1] >= FRESHNESS_SECONDS:
            return "Wait for a current reading from this output."
        if observed[0] is not request.expected:
            return "The output state changed before the command was sent."
        if request.field == "ac_switch" and request.expected and request.ac_off_confirmed is not True:
            return "Turning off AC requires a separate confirmation."
        return ""
