"""Deployment Sequencer."""
from ...bus.base_app import BaseApp, OperationalState

class DeploymentSequencer(BaseApp):
    def __init__(self):
        super().__init__("deployment_sequencer", priority=3)
        self._mechanisms = {}

    def _on_initialize(self):
        pass

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def deploy(self, mechanism_id):
        self._mechanisms[mechanism_id] = 'DEPLOYED'

    def get_telemetry(self):
        t = super().get_telemetry()
        t['mechanisms'] = self._mechanisms.copy()
        return t
