"""Battery Manager - SOC tracking, voltage model, DOD enforcement."""

import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import BatteryReport, FaultReport


class BatteryManager(BaseApp):
    def __init__(self):
        super().__init__("battery_mgr", priority=2)
        self._num_strings = 2
        self._cells_per_string = 8
        self._cell_capacity_Ah = 50.0
        self._cell_nominal_voltage_V = 3.7
        self._cell_internal_resistance_ohm = 0.005
        self._max_dod = 0.30
        self._charge_efficiency = 0.97
        self._discharge_efficiency = 0.98
        self._temp_capacity_coeff = -0.005
        self._eol_capacity_factor = 0.80
        self._soc = 1.0  # state of charge (0-1)
        self._voltage_V = 0.0
        self._current_A = 0.0
        self._temperature_K = 288.0
        self._state = "BALANCED"  # CHARGING, DISCHARGING, BALANCED
        # OCV lookup: (SOC, voltage_V) - 5 point table
        self._ocv_table = [(0.0, 3.0), (0.25, 3.4), (0.5, 3.6), (0.75, 3.8), (1.0, 4.15)]

    def _on_initialize(self):
        eps_cfg = self._config.get('eps', {})
        bat_cfg = eps_cfg.get('battery', {})
        self._num_strings = bat_cfg.get('num_strings', 2)
        self._cells_per_string = bat_cfg.get('cells_per_string', 8)
        self._cell_capacity_Ah = bat_cfg.get('cell_capacity_Ah', 50.0)
        self._cell_nominal_voltage_V = bat_cfg.get('cell_nominal_voltage_V', 3.7)
        self._cell_internal_resistance_ohm = bat_cfg.get('cell_internal_resistance_ohm', 0.005)
        self._max_dod = bat_cfg.get('max_dod', 0.30)
        self._charge_efficiency = bat_cfg.get('charge_efficiency', 0.97)
        self._discharge_efficiency = bat_cfg.get('discharge_efficiency', 0.98)
        self._temp_capacity_coeff = bat_cfg.get('temperature_capacity_coeff', -0.005)
        self._eol_capacity_factor = bat_cfg.get('eol_capacity_factor', 0.80)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        # Update voltage from OCV model
        self._voltage_V = self._compute_voltage()
        met = self._clock.met_s if self._clock else 0
        # Check DOD limit
        if self._soc <= (1.0 - self._max_dod):
            self._publish(FaultReport(
                source_app_id=self._app_id,
                timestamp_met_s=met,
                fault_source="battery",
                fault_code="DOD_LIMIT",
                severity="WARNING",
                description=f"Battery DOD limit reached: SOC={self._soc:.3f}",
            ))
        self._publish(BatteryReport(
            source_app_id=self._app_id,
            timestamp_met_s=met,
            soc=self._soc,
            voltage_V=self._voltage_V,
            current_A=self._current_A,
            temperature_K=self._temperature_K,
            capacity_remaining_Ah=self._soc * self._total_capacity_Ah,
            state=self._state,
        ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def update_power(self, net_power_W: float, dt_s: float):
        """Update battery state based on net power (positive = charging)."""
        bus_V = self._voltage_V if self._voltage_V > 0 else self._cell_nominal_voltage_V * self._cells_per_string
        current_A = net_power_W / bus_V if bus_V > 0 else 0
        if net_power_W > 0:
            self._state = "CHARGING"
            effective_current = current_A * self._charge_efficiency
        elif net_power_W < 0:
            self._state = "DISCHARGING"
            effective_current = current_A / self._discharge_efficiency
        else:
            self._state = "BALANCED"
            effective_current = 0
        self._current_A = current_A
        # SOC integration
        delta_Ah = effective_current * (dt_s / 3600.0)
        self._soc += delta_Ah / self._total_capacity_Ah
        self._soc = np.clip(self._soc, 0.0, 1.0)

    def _compute_voltage(self) -> float:
        ocv = self._interpolate_ocv(self._soc)
        pack_ocv = ocv * self._cells_per_string
        ir_drop = self._current_A * self._cell_internal_resistance_ohm * self._cells_per_string
        return pack_ocv - ir_drop

    def _interpolate_ocv(self, soc: float) -> float:
        for i in range(len(self._ocv_table) - 1):
            s0, v0 = self._ocv_table[i]
            s1, v1 = self._ocv_table[i + 1]
            if s0 <= soc <= s1:
                frac = (soc - s0) / (s1 - s0) if s1 > s0 else 0
                return v0 + frac * (v1 - v0)
        if soc <= 0:
            return self._ocv_table[0][1]
        return self._ocv_table[-1][1]

    @property
    def _total_capacity_Ah(self) -> float:
        return self._cell_capacity_Ah * self._num_strings

    @property
    def soc(self):
        return self._soc

    @property
    def voltage_V(self):
        return self._voltage_V

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({
            'soc': self._soc, 'voltage_V': self._voltage_V,
            'current_A': self._current_A, 'temperature_K': self._temperature_K,
            'state': self._state, 'capacity_remaining_Ah': self._soc * self._total_capacity_Ah,
        })
        return t
