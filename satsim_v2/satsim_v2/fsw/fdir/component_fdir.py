"""Component FDIR - Level 1."""
from ...bus.base_app import BaseApp, OperationalState

class ComponentFDIR(BaseApp):
    def __init__(self):
        super().__init__("component_fdir", priority=4)
        self._fault_counts = {}

    def _on_initialize(self):
        self._subscribe("FaultReport", self._handle_fault)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_fault(self, msg):
        src = msg.fault_source if hasattr(msg, 'fault_source') else 'unknown'
        self._fault_counts[src] = self._fault_counts.get(src, 0) + 1

    def get_telemetry(self):
        t = super().get_telemetry()
        t['fault_counts'] = self._fault_counts.copy()
        return t
