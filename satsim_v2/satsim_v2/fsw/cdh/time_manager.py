"""Time Manager - spacecraft master clock and time distribution."""

from ...bus.base_app import BaseApp, OperationalState


class TimeManager(BaseApp):
    def __init__(self):
        super().__init__("time_manager", priority=0)
        self._time_correction_s = 0.0
        self._leap_seconds = 37  # current TAI-UTC offset

    def _on_initialize(self):
        pass

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def get_utc(self):
        if self._clock:
            return self._clock.now()
        return None

    def get_met_s(self) -> float:
        if self._clock:
            return self._clock.met_s + self._time_correction_s
        return 0.0

    def apply_time_correction(self, correction_s: float):
        self._time_correction_s += correction_s

    def get_telemetry(self):
        t = super().get_telemetry()
        t['met_s'] = self.get_met_s()
        t['time_correction_s'] = self._time_correction_s
        t['leap_seconds'] = self._leap_seconds
        return t
