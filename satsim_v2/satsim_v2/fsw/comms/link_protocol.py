"""Link Protocol - CCSDS TC/TM data link and CFDP."""
from ...bus.base_app import BaseApp, OperationalState

class LinkProtocol(BaseApp):
    def __init__(self):
        super().__init__("link_protocol", priority=2)
        self._virtual_channels = {'VC0': 'housekeeping', 'VC1': 'science', 'VC2': 'replay'}
        self._ber = 1e-6
        self._cfdp_mode = 'class_1'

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
        t.update({'virtual_channels': self._virtual_channels, 'ber': self._ber})
        return t
