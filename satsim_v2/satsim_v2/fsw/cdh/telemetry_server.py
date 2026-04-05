"""Telemetry Server - collects and packages housekeeping telemetry."""

from collections import deque
from ...bus.base_app import BaseApp, OperationalState
from ...telemetry.packet import CCSDSPacket


class TelemetryServer(BaseApp):
    def __init__(self):
        super().__init__("telemetry_server", priority=0)
        self._apid_map = {}  # app_id -> APID int
        self._next_apid = 1
        self._seq_counts = {}
        self._downlink_queue = deque(maxlen=1000)
        self._wod_buffer = deque(maxlen=10000)
        self._latest_telemetry = {}
        self._registered_apps = []
        self._collection_rate_s = 1.0
        self._last_collection_met_s = 0.0

    def _on_initialize(self):
        pass

    def register_telemetry_source(self, app):
        self._registered_apps.append(app)
        self._apid_map[app.app_id] = self._next_apid
        self._seq_counts[app.app_id] = 0
        self._next_apid += 1

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        met = self._clock.met_s if self._clock else 0
        if met - self._last_collection_met_s >= self._collection_rate_s:
            self._collect_telemetry(met)
            self._last_collection_met_s = met
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _collect_telemetry(self, met_s: float):
        for app in self._registered_apps:
            try:
                tlm = app.get_telemetry()
                self._latest_telemetry[app.app_id] = tlm
                apid = self._apid_map.get(app.app_id, 0)
                seq = self._seq_counts.get(app.app_id, 0)
                import json
                data = json.dumps(tlm).encode('utf-8')
                pkt = CCSDSPacket(apid=apid, seq_count=seq & 0x3FFF, time_code=met_s, data=data)
                self._downlink_queue.append(pkt)
                self._seq_counts[app.app_id] = seq + 1
            except Exception:
                pass

    def get_parameter(self, app_id: str, param_name: str):
        tlm = self._latest_telemetry.get(app_id, {})
        return tlm.get(param_name)

    def flush_downlink(self) -> list:
        packets = list(self._downlink_queue)
        self._downlink_queue.clear()
        return packets

    def get_telemetry(self):
        t = super().get_telemetry()
        t['queue_depth'] = len(self._downlink_queue)
        t['sources_registered'] = len(self._registered_apps)
        return t
