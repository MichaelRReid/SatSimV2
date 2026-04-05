"""Power Budget Manager - predicts power balance for future orbits."""
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import PowerBudgetWarning

class PowerBudgetManager(BaseApp):
    def __init__(self):
        super().__init__("power_budget", priority=2)
        self._predicted_generation_Wh = 0.0
        self._predicted_consumption_Wh = 0.0
        self._energy_margin_Wh = 0.0
        self._warning_issued = False
        self._current_generation_W = 0.0
        self._current_load_W = 0.0
        self._orbit_period_s = 5677.0

    def _on_initialize(self):
        self._subscribe("PowerBusReport", self._handle_power_bus)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        sunlit_fraction = 0.6
        self._predicted_generation_Wh = (self._current_generation_W * sunlit_fraction * self._orbit_period_s / 3600.0)
        self._predicted_consumption_Wh = self._current_load_W * self._orbit_period_s / 3600.0
        self._energy_margin_Wh = self._predicted_generation_Wh - self._predicted_consumption_Wh
        if self._energy_margin_Wh < 0 and not self._warning_issued:
            met = self._clock.met_s if self._clock else 0
            self._publish(PowerBudgetWarning(
                source_app_id=self._app_id, timestamp_met_s=met,
                predicted_deficit_Wh=abs(self._energy_margin_Wh),
                time_to_deficit_s=self._orbit_period_s, recommendation="Reduce non-essential loads",
            ))
            self._warning_issued = True
        elif self._energy_margin_Wh >= 0:
            self._warning_issued = False
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_power_bus(self, msg):
        if hasattr(msg, 'generation_W'):
            self._current_generation_W = msg.generation_W
        if hasattr(msg, 'total_load_W'):
            self._current_load_W = msg.total_load_W

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({'predicted_generation_Wh': self._predicted_generation_Wh,
                  'predicted_consumption_Wh': self._predicted_consumption_Wh,
                  'energy_margin_Wh': self._energy_margin_Wh})
        return t
