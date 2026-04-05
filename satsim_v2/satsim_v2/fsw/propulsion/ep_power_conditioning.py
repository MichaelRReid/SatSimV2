"""Electric Propulsion Power Conditioning Unit."""
from ...bus.base_app import BaseApp, OperationalState

class EPPowerConditioning(BaseApp):
    def __init__(self):
        super().__init__("ep_power_conditioning", priority=2)
        self._efficiency = 0.95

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
        t['efficiency'] = self._efficiency
        return t
