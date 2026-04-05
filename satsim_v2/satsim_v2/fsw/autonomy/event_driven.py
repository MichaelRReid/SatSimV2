"""Event-Driven autonomy."""
from ...bus.base_app import BaseApp, OperationalState

class EventDrivenAutonomy(BaseApp):
    def __init__(self):
        super().__init__("event_driven_autonomy", priority=3)
        self._rules = []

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
        t['num_rules'] = len(self._rules)
        return t
