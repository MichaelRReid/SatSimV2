"""Telemetry Limit Monitor."""
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import LimitViolationEvent

class TelemetryLimitMonitor(BaseApp):
    def __init__(self):
        super().__init__("limit_monitor", priority=4)
        self._limit_tables = {}
        self._last_violation_met = {}
        self._suppression_s = 10.0

    def _on_initialize(self):
        fdir_cfg = self._config.get('fdir', {})
        self._suppression_s = fdir_cfg.get('limit_monitor', {}).get('repeat_suppression_s', 10.0)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def check_value(self, param_name, value, app_id, met_s):
        if param_name in self._limit_tables:
            for color, threshold in self._limit_tables[param_name].items():
                if 'high' in color and value > threshold:
                    self._emit(param_name, value, color, threshold, app_id, met_s)
                elif 'low' in color and value < threshold:
                    self._emit(param_name, value, color, threshold, app_id, met_s)

    def _emit(self, param, value, color, threshold, app_id, met_s):
        key = f"{param}_{color}"
        if met_s - self._last_violation_met.get(key, -999) < self._suppression_s:
            return
        self._last_violation_met[key] = met_s
        self._publish(LimitViolationEvent(
            source_app_id=self._app_id, timestamp_met_s=met_s,
            parameter_name=param, value=value, limit_color=color,
            limit_value=threshold, app_id=app_id,
        ))

    def register_limits(self, param_name, limits):
        self._limit_tables[param_name] = limits

    def get_telemetry(self):
        t = super().get_telemetry()
        t['monitored_parameters'] = len(self._limit_tables)
        return t
