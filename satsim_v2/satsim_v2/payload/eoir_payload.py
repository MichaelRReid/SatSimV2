"""EOIR Payload - electro-optical/infrared imaging."""
import math
import uuid
from .base_payload import BasePayload, PayloadPowerState
from ..uci.messages import ImageryReport, FaultReport

class EOIRPayload(BasePayload):
    def __init__(self, payload_id="EOIR_PRIMARY_01"):
        super().__init__(payload_id, priority=3)
        self._modes = []
        self._niirs_baseline = 4.5
        self._min_temp_K = 215.0
        self._max_temp_K = 230.0
        self._thermal_node = "eoir_focal_plane"
        self._bits_per_pixel = 12
        self._compression_ratio = 4.0
        self._array_pixels = [4096, 4096]
        self._active_collection = None
        self._thermal_model = None

    def _init_from_config(self, cfg):
        fp = cfg.get('focal_plane', {})
        self._modes = fp.get('modes', [])
        self._array_pixels = fp.get('array_pixels', [4096, 4096])
        self._niirs_baseline = cfg.get('niirs_baseline', 4.5)
        self._min_temp_K = cfg.get('min_operational_temp_K', 215.0)
        self._max_temp_K = cfg.get('max_operational_temp_K', 230.0)
        self._thermal_node = cfg.get('thermal_node', 'eoir_focal_plane')
        data_cfg = cfg.get('data', {})
        self._bits_per_pixel = data_cfg.get('raw_bits_per_pixel', 12)
        self._compression_ratio = data_cfg.get('compression_ratio', 4.0)
        self._subscribe("ImageryCapabilityCommand", self._handle_imagery_cmd)

    def set_thermal_model(self, thermal_model):
        self._thermal_model = thermal_model

    def collect(self, task: dict) -> dict:
        if self._power_state != PayloadPowerState.OPERATIONAL:
            if self._power_state == PayloadPowerState.STANDBY:
                self.command_warmup()
            return {'status': 'NOT_READY', 'reason': f'Power state: {self._power_state.value}'}
        # Thermal check
        if self._thermal_model:
            temp = self._thermal_model.get_node_temperature(self._thermal_node)
            if temp < self._min_temp_K or temp > self._max_temp_K:
                met = self._clock.met_s if self._clock else 0
                self._publish(FaultReport(
                    source_app_id=self._app_id, timestamp_met_s=met,
                    fault_source=self._payload_id, fault_code="THERMAL_VIOLATION",
                    severity="WARNING", description=f"Focal plane temp {temp:.1f}K out of range",
                ))
                return {'status': 'ABORTED', 'reason': 'Thermal constraint violated'}
        mode = task.get('mode', 'VISIBLE')
        resolution_m = task.get('resolution_m', 3.0)
        duration_s = task.get('duration_s', 60)
        gsd_m = 2.8
        for m in self._modes:
            if m.get('id') == mode:
                gsd_m = m.get('gsd_m_at_550km', 2.8)
                break
        niirs = self._niirs_baseline - 0.5 * math.log2(max(resolution_m / gsd_m, 0.1))
        data_size_MB = (self._array_pixels[0] * self._array_pixels[1] * self._bits_per_pixel /
                        self._compression_ratio / 8 / 1e6)
        self._data_generated_bytes += int(data_size_MB * 1e6)
        collection_id = str(uuid.uuid4())[:8]
        met = self._clock.met_s if self._clock else 0
        report = ImageryReport(
            source_app_id=self._app_id, timestamp_met_s=met,
            collection_id=collection_id, status="COMPLETE", niirs_rating=niirs,
            cloud_cover_pct=0.0, gsd_m=gsd_m, file_path=f"/science_data/{collection_id}.nitf",
            start_met_s=met, end_met_s=met + duration_s, data_size_MB=data_size_MB,
        )
        self._publish(report)
        return {'status': 'COMPLETE', 'collection_id': collection_id, 'niirs': niirs,
                'data_size_MB': data_size_MB, 'report': report}

    def _handle_imagery_cmd(self, msg):
        if hasattr(msg, 'target_lat_deg'):
            task = {'target_lat_deg': msg.target_lat_deg, 'target_lon_deg': msg.target_lon_deg,
                    'mode': msg.mode if hasattr(msg, 'mode') else 'VISIBLE',
                    'resolution_m': msg.resolution_m if hasattr(msg, 'resolution_m') else 3.0,
                    'duration_s': msg.duration_s if hasattr(msg, 'duration_s') else 60}
            self.collect(task)
