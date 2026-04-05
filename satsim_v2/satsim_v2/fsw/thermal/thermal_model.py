"""Thermal Model - lumped node thermal analysis."""
import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import ThermalNodeReport
from ...constants import STEFAN_BOLTZMANN_W_m2_K4, SOLAR_CONSTANT_W_m2, EARTH_IR_W_m2, EARTH_ALBEDO

class ThermalModel(BaseApp):
    def __init__(self):
        super().__init__("thermal_model", priority=3)
        self._nodes = {}
        self._heater_power = {}
        self._internal_power = {}
        self._shadow_factor = 1.0

    def _on_initialize(self):
        thermal_cfg = self._config.get('thermal', {})
        for node_cfg in thermal_cfg.get('nodes', []):
            nid = node_cfg['id']
            self._nodes[nid] = {
                'mass_kg': node_cfg.get('mass_kg', 10.0),
                'specific_heat_J_kgK': node_cfg.get('specific_heat_J_kgK', 900.0),
                'temperature_K': node_cfg.get('initial_temp_K', 293.0),
                'emissivity': node_cfg.get('emissivity', 0.85),
                'absorptivity': node_cfg.get('absorptivity', 0.9),
                'area_m2': node_cfg.get('area_m2', 1.0),
            }

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        for nid, node in self._nodes.items():
            self._update_node(nid, node, dt_s)
        met = self._clock.met_s if self._clock else 0
        temps = {nid: node['temperature_K'] for nid, node in self._nodes.items()}
        self._publish(ThermalNodeReport(
            source_app_id=self._app_id, timestamp_met_s=met, node_temperatures=temps,
        ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _update_node(self, nid, node, dt_s):
        T = node['temperature_K']
        m = node['mass_kg']
        cp = node['specific_heat_J_kgK']
        eps = node['emissivity']
        alpha = node['absorptivity']
        A = node['area_m2']
        Q_solar = alpha * SOLAR_CONSTANT_W_m2 * A * self._shadow_factor * 0.25
        Q_ir = alpha * EARTH_IR_W_m2 * A * 0.25
        Q_albedo = alpha * SOLAR_CONSTANT_W_m2 * EARTH_ALBEDO * A * self._shadow_factor * 0.1
        Q_internal = self._internal_power.get(nid, 0.0)
        Q_heater = self._heater_power.get(nid, 0.0)
        Q_rad = eps * STEFAN_BOLTZMANN_W_m2_K4 * A * T**4
        dT_dt = (Q_solar + Q_albedo + Q_ir + Q_internal + Q_heater - Q_rad) / (m * cp)
        node['temperature_K'] = T + dT_dt * dt_s

    def set_shadow_factor(self, factor: float):
        self._shadow_factor = factor

    def set_heater_power(self, node_id: str, power_W: float):
        self._heater_power[node_id] = power_W

    def set_internal_power(self, node_id: str, power_W: float):
        self._internal_power[node_id] = power_W

    def get_node_temperature(self, node_id: str) -> float:
        return self._nodes.get(node_id, {}).get('temperature_K', 0.0)

    def get_all_temperatures(self) -> dict:
        return {nid: n['temperature_K'] for nid, n in self._nodes.items()}

    def get_telemetry(self):
        t = super().get_telemetry()
        t['node_temperatures'] = self.get_all_temperatures()
        return t
