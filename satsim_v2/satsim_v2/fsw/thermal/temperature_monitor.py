"""Temperature Monitor - limit checking and rate-of-change monitoring."""
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import ThermalLimitEvent

class TemperatureMonitor(BaseApp):
    def __init__(self):
        super().__init__("temperature_monitor", priority=3)
        self._limits = {}
        self._prev_temperatures = {}
        self._last_violation_met = {}
        self._suppression_s = 10.0
        self._rate_threshold_K_per_min = 2.0
        self._thermal_model = None

    def _on_initialize(self):
        thermal_cfg = self._config.get('thermal', {})
        self._limits = thermal_cfg.get('limits', {})
        fdir_cfg = self._config.get('fdir', {})
        lm_cfg = fdir_cfg.get('limit_monitor', {})
        self._suppression_s = lm_cfg.get('repeat_suppression_s', 10.0)
        self._rate_threshold_K_per_min = lm_cfg.get('rate_of_change_threshold_K_per_min', 2.0)

    def set_thermal_model(self, thermal_model):
        self._thermal_model = thermal_model

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if not self._thermal_model:
            return
        met = self._clock.met_s if self._clock else 0
        temps = self._thermal_model.get_all_temperatures()
        for node_id, temp_K in temps.items():
            if node_id in self._limits:
                self._check_limits(node_id, temp_K, met)
            if node_id in self._prev_temperatures and dt_s > 0:
                rate = abs(temp_K - self._prev_temperatures[node_id]) / dt_s * 60.0
                if rate > self._rate_threshold_K_per_min:
                    self._emit_violation(node_id, temp_K, "RATE", rate, met)
            self._prev_temperatures[node_id] = temp_K
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _check_limits(self, node_id, temp_K, met_s):
        lim = self._limits[node_id]
        if temp_K < lim.get('red_low_K', 0):
            self._emit_violation(node_id, temp_K, "RED_LOW", lim['red_low_K'], met_s)
        elif temp_K < lim.get('yellow_low_K', 0):
            self._emit_violation(node_id, temp_K, "YELLOW_LOW", lim['yellow_low_K'], met_s)
        elif temp_K > lim.get('red_high_K', 9999):
            self._emit_violation(node_id, temp_K, "RED_HIGH", lim['red_high_K'], met_s)
        elif temp_K > lim.get('yellow_high_K', 9999):
            self._emit_violation(node_id, temp_K, "YELLOW_HIGH", lim['yellow_high_K'], met_s)

    def _emit_violation(self, node_id, temp_K, limit_type, limit_value, met_s):
        key = f"{node_id}_{limit_type}"
        if met_s - self._last_violation_met.get(key, -999) < self._suppression_s:
            return
        self._last_violation_met[key] = met_s
        self._publish(ThermalLimitEvent(
            source_app_id=self._app_id, timestamp_met_s=met_s,
            node_id=node_id, temperature_K=temp_K, limit_type=limit_type, limit_value_K=limit_value,
        ))

    def get_telemetry(self):
        t = super().get_telemetry()
        t['monitored_nodes'] = list(self._limits.keys())
        return t
