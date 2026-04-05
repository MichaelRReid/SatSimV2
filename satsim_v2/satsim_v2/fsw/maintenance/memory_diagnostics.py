"""Memory Diagnostics."""
from ...bus.base_app import BaseApp, OperationalState

class MemoryDiagnostics(BaseApp):
    def __init__(self):
        super().__init__("memory_diagnostics", priority=3)
        self._total_memory_bytes = 256 * 1024 * 1024
        self._used_memory_bytes = 64 * 1024 * 1024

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
        t.update({'total_memory_bytes': self._total_memory_bytes,
                  'used_memory_bytes': self._used_memory_bytes})
        return t
