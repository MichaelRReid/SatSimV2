"""ATR Processor - Automatic Target Recognition."""

import math
from ..bus.base_app import BaseApp, OperationalState
from ..uci.messages import TargetDetectionReport


class ATRProcessor(BaseApp):
    def __init__(self):
        super().__init__("atr_processor", priority=3)
        self._detections = []
        self._niirs_threshold = 4.0
        self._resolution_threshold_m = 3.0

    def _on_initialize(self):
        self._subscribe("ImageryReport", self._handle_imagery)
        self._subscribe("SARImageReport", self._handle_sar)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_imagery(self, msg):
        niirs = msg.niirs_rating if hasattr(msg, 'niirs_rating') else 0
        if niirs >= self._niirs_threshold:
            p_d = self.compute_detection_probability(niirs)
            cloud = msg.cloud_cover_pct if hasattr(msg, 'cloud_cover_pct') else 0
            if cloud > 50:
                p_d *= 0.3
            targets = 1 if p_d > 0.5 else 0
            met = self._clock.met_s if self._clock else 0
            cid = msg.collection_id if hasattr(msg, 'collection_id') else ''
            report = TargetDetectionReport(
                source_app_id=self._app_id, timestamp_met_s=met,
                image_id=cid, targets_detected=targets,
                detection_probability=p_d, false_alarm_rate=0.01,
            )
            self._publish(report)
            self._detections.append(report)

    def _handle_sar(self, msg):
        res = msg.range_res_m if hasattr(msg, 'range_res_m') else 999
        if res <= self._resolution_threshold_m:
            p_d = min(0.9, 1.0 - res / 10.0)
            met = self._clock.met_s if self._clock else 0
            cid = msg.collection_id if hasattr(msg, 'collection_id') else ''
            self._publish(TargetDetectionReport(
                source_app_id=self._app_id, timestamp_met_s=met,
                image_id=cid, targets_detected=1,
                detection_probability=p_d, false_alarm_rate=0.02,
            ))

    @staticmethod
    def compute_detection_probability(niirs: float) -> float:
        """P_d = sigmoid((niirs - 3.0) * 1.5)."""
        return 1.0 / (1.0 + math.exp(-(niirs - 3.0) * 1.5))

    def get_telemetry(self):
        t = super().get_telemetry()
        t['total_detections'] = len(self._detections)
        return t
