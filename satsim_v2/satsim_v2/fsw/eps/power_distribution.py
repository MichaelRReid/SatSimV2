"""Power Distribution - bus voltage management and load shedding."""

from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import PowerBusReport


class PowerDistribution(BaseApp):
    def __init__(self):
        super().__init__("power_distribution", priority=2)
        self._bus_voltage_V = 28.0
        self._total_load_W = 0.0
        self._generation_W = 0.0
        self._net_balance_W = 0.0
        self._shed_loads = []
        self._load_shed_table = []
        self._app_power_draws = {}
        self._battery_mgr = None

    def _on_initialize(self):
        eps_cfg = self._config.get('eps', {})
        pd_cfg = eps_cfg.get('power_distribution', {})
        self._bus_voltage_V = pd_cfg.get('bus_voltage_V', 28.0)
        self._load_shed_table = pd_cfg.get('load_shed_priority_table', [])
        self._load_shed_table.sort(key=lambda x: x.get('priority', 0), reverse=True)
        self._subscribe("SolarArrayReport", self._handle_solar)
        self._subscribe("PayloadPowerReport", self._handle_payload_power)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        self._total_load_W = sum(self._app_power_draws.values())
        self._net_balance_W = self._generation_W - self._total_load_W

        # Load shedding if in deficit
        self._shed_loads = []
        if self._net_balance_W < 0:
            self._execute_load_shed()

        # Update battery
        if self._battery_mgr:
            self._battery_mgr.update_power(self._net_balance_W, dt_s)

        met = self._clock.met_s if self._clock else 0
        self._publish(PowerBusReport(
            source_app_id=self._app_id,
            timestamp_met_s=met,
            bus_voltage_V=self._bus_voltage_V,
            total_load_W=self._total_load_W,
            generation_W=self._generation_W,
            net_balance_W=self._net_balance_W,
            shed_loads=self._shed_loads,
        ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _execute_load_shed(self):
        deficit = -self._net_balance_W
        for entry in self._load_shed_table:
            if deficit <= 0:
                break
            name = entry.get('name', '')
            power = entry.get('power_W', 0)
            if name in self._app_power_draws:
                self._shed_loads.append(name)
                deficit -= power
                self._total_load_W -= power
                self._net_balance_W += power

    def _handle_solar(self, msg):
        if hasattr(msg, 'total_power_W'):
            self._generation_W = msg.total_power_W

    def _handle_payload_power(self, msg):
        if hasattr(msg, 'payload_id') and hasattr(msg, 'power_draw_W'):
            self._app_power_draws[msg.payload_id] = msg.power_draw_W

    def set_battery_manager(self, battery_mgr):
        self._battery_mgr = battery_mgr

    def register_load(self, app_id: str, power_W: float):
        self._app_power_draws[app_id] = power_W

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({
            'bus_voltage_V': self._bus_voltage_V,
            'total_load_W': self._total_load_W,
            'generation_W': self._generation_W,
            'net_balance_W': self._net_balance_W,
            'shed_loads': self._shed_loads,
        })
        return t
