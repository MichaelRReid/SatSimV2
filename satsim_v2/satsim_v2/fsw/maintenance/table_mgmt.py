"""Table Management App."""
from ...bus.base_app import BaseApp, OperationalState

class TableManagementApp(BaseApp):
    def __init__(self):
        super().__init__("table_mgmt", priority=3)

    def _on_initialize(self):
        self._subscribe("LoadTableCommand", self._handle_load)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_load(self, msg):
        pass

    def get_telemetry(self):
        return super().get_telemetry()
