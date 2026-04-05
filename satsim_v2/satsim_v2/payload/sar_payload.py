"""SAR Payload - synthetic aperture radar."""
import math
import uuid
from .base_payload import BasePayload, PayloadPowerState
from ..uci.messages import SARImageReport
from ..constants import C_LIGHT_m_s

class SARPayload(BasePayload):
    def __init__(self, payload_id="SAR_01"):
        super().__init__(payload_id, priority=3)
        self._frequency_GHz = 9.6
        self._bandwidth_MHz = 200.0
        self._peak_power_W = 1000.0
        self._antenna_size_m = [3.0, 0.5]
        self._polarization = "HH_VV"
        self._swath_width_km = 30.0
        self._resolution_m = 1.0
        self._duty_cycle_max = 0.15
        self._collection_time_this_orbit_s = 0.0
        self._orbit_period_s = 5677.0
        self._last_orbit_reset_met_s = 0.0
        self._compression_ratio = 6.0
        self._raw_data_rate_Gbps = 1.2
        self._max_collection_time_s = 120

    def _init_from_config(self, cfg):
        radar = cfg.get('radar', {})
        self._frequency_GHz = radar.get('frequency_GHz', 9.6)
        self._bandwidth_MHz = radar.get('bandwidth_MHz', 200.0)
        self._peak_power_W = radar.get('peak_power_W', 1000.0)
        self._antenna_size_m = radar.get('antenna_size_m', [3.0, 0.5])
        self._polarization = radar.get('polarization', 'HH_VV')
        self._swath_width_km = radar.get('swath_width_km', 30.0)
        self._resolution_m = radar.get('resolution_m', 1.0)
        self._duty_cycle_max = cfg.get('duty_cycle_max_per_orbit', 0.15)
        data_cfg = cfg.get('data', {})
        self._raw_data_rate_Gbps = data_cfg.get('raw_data_rate_Gbps', 1.2)
        self._compression_ratio = data_cfg.get('onboard_compression_ratio', 6.0)
        self._max_collection_time_s = data_cfg.get('max_collection_time_s', 120)
        self._subscribe("SARCollectionCommand", self._handle_sar_cmd)

    def collect(self, task: dict) -> dict:
        if self._power_state != PayloadPowerState.OPERATIONAL:
            if self._power_state == PayloadPowerState.STANDBY:
                self.command_warmup()
            return {'status': 'NOT_READY'}
        met = self._clock.met_s if self._clock else 0
        if met - self._last_orbit_reset_met_s > self._orbit_period_s:
            self._collection_time_this_orbit_s = 0.0
            self._last_orbit_reset_met_s = met
        duration_s = min(task.get('duration_s', 30), self._max_collection_time_s)
        max_time = self._duty_cycle_max * self._orbit_period_s
        if self._collection_time_this_orbit_s + duration_s > max_time:
            return {'status': 'REJECTED', 'reason': 'Duty cycle limit exceeded'}
        self._collection_time_this_orbit_s += duration_s
        range_res_m = C_LIGHT_m_s / (2 * self._bandwidth_MHz * 1e6)
        azimuth_res_m = self._antenna_size_m[0] / 2.0
        data_size_MB = self._raw_data_rate_Gbps * duration_s / self._compression_ratio / 8 * 1000
        self._data_generated_bytes += int(data_size_MB * 1e6)
        collection_id = str(uuid.uuid4())[:8]
        report = SARImageReport(
            source_app_id=self._app_id, timestamp_met_s=met,
            collection_id=collection_id, mode="STRIPMAP",
            swath_width_km=self._swath_width_km, range_res_m=range_res_m,
            azimuth_res_m=azimuth_res_m, data_size_MB=data_size_MB,
            polarization=self._polarization,
        )
        self._publish(report)
        return {'status': 'COMPLETE', 'collection_id': collection_id,
                'range_res_m': range_res_m, 'data_size_MB': data_size_MB, 'report': report}

    def _handle_sar_cmd(self, msg):
        task = {'duration_s': msg.duration_s if hasattr(msg, 'duration_s') else 30}
        self.collect(task)
