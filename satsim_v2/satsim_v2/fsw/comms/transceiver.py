"""Transceiver Control - link state management and data throughput."""
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import LinkStatusReport

class TransceiverControl(BaseApp):
    def __init__(self):
        super().__init__("transceiver", priority=2)
        self._links = {}
        self._bytes_downlinked = 0
        self._bytes_uplinked = 0
        self._in_contact = False

    def _on_initialize(self):
        comms_cfg = self._config.get('comms', {})
        for link_cfg in comms_cfg.get('links', []):
            self._links[link_cfg['id']] = {
                'band': link_cfg.get('band', 'S'), 'data_rate_bps': link_cfg.get('data_rate_bps', 1e6),
                'state': 'IDLE', 'bytes_transferred': 0, 'contact_duration_s': 0.0,
            }

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        met = self._clock.met_s if self._clock else 0
        for lid, link in self._links.items():
            if self._in_contact and link['state'] == 'IDLE':
                link['state'] = 'TX'
            elif not self._in_contact and link['state'] == 'TX':
                link['state'] = 'IDLE'
            if link['state'] == 'TX':
                b = int(link['data_rate_bps'] * dt_s / 8)
                link['bytes_transferred'] += b
                self._bytes_downlinked += b
                link['contact_duration_s'] += dt_s
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def set_contact_state(self, in_contact: bool):
        self._in_contact = in_contact

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({'links': {lid: l['state'] for lid, l in self._links.items()},
                  'bytes_downlinked': self._bytes_downlinked, 'in_contact': self._in_contact})
        return t
