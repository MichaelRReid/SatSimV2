"""Antenna model."""
from ...bus.base_app import BaseApp, OperationalState

class Antenna(BaseApp):
    def __init__(self):
        super().__init__("antenna", priority=2)
        self._gain_dBi = 6.0

    def _on_initialize(self):
        pass

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def get_telemetry(self):
        t = super().get_telemetry()
        t['gain_dBi'] = self._gain_dBi
        return t
