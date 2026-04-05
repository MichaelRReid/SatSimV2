"""Solar Array Manager - models solar panel power generation."""

import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import SolarArrayReport
from ...constants import SOLAR_CONSTANT_W_m2, T_ZERO_K


class SolarArrayManager(BaseApp):
    def __init__(self):
        super().__init__("solar_array_mgr", priority=2)
        self._num_wings = 2
        self._panels_per_wing = 3
        self._panel_area_m2 = 1.2
        self._cell_efficiency = 0.295
        self._packing_factor = 0.85
        self._degradation_rate_per_year = 0.015
        self._temp_coefficient = -0.0035
        self._normal_vector = np.array([0.0, 1.0, 0.0])
        self._power_W_per_wing = [0.0, 0.0]
        self._total_power_W = 0.0
        self._eclipse_state = False
        self._degradation_factor = 1.0
        self._panel_temp_K = 300.0

    def _on_initialize(self):
        eps_cfg = self._config.get('eps', {})
        sa_cfg = eps_cfg.get('solar_arrays', {})
        self._num_wings = sa_cfg.get('num_wings', 2)
        self._panels_per_wing = sa_cfg.get('panels_per_wing', 3)
        self._panel_area_m2 = sa_cfg.get('panel_area_m2', 1.2)
        self._cell_efficiency = sa_cfg.get('cell_efficiency', 0.295)
        self._packing_factor = sa_cfg.get('packing_factor', 0.85)
        self._degradation_rate_per_year = sa_cfg.get('degradation_rate_per_year', 0.015)
        self._temp_coefficient = sa_cfg.get('temperature_coefficient', -0.0035)
        nv = sa_cfg.get('normal_vector_body_frame', [0.0, 1.0, 0.0])
        self._normal_vector = np.array(nv)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        met = self._clock.met_s if self._clock else 0
        # Update degradation based on mission elapsed time
        years_elapsed = met / (365.25 * 86400)
        self._degradation_factor = (1.0 - self._degradation_rate_per_year) ** years_elapsed

        if self._eclipse_state:
            self._power_W_per_wing = [0.0] * self._num_wings
            self._total_power_W = 0.0
        else:
            total_area = self._panels_per_wing * self._panel_area_m2 * self._packing_factor
            # Temperature derating
            temp_ref_K = T_ZERO_K + 25.0
            delta_T = self._panel_temp_K - temp_ref_K
            temp_factor = max(0.0, 1.0 + self._temp_coefficient * delta_T)
            # Power per wing (simplified: assume normal incidence for NADIR pointing)
            power_per_wing = (SOLAR_CONSTANT_W_m2 * total_area * self._cell_efficiency *
                              self._degradation_factor * temp_factor * 0.97)  # MPPT factor
            self._power_W_per_wing = [power_per_wing] * self._num_wings
            self._total_power_W = sum(self._power_W_per_wing)

        self._publish(SolarArrayReport(
            source_app_id=self._app_id,
            timestamp_met_s=met,
            power_W_per_wing=self._power_W_per_wing,
            total_power_W=self._total_power_W,
            efficiency=self._cell_efficiency * self._degradation_factor,
            degradation_factor=self._degradation_factor,
            eclipse_state=self._eclipse_state,
        ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def set_eclipse_state(self, in_eclipse: bool):
        self._eclipse_state = in_eclipse

    @property
    def total_power_W(self):
        return self._total_power_W

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({
            'total_power_W': self._total_power_W,
            'power_W_per_wing': self._power_W_per_wing,
            'eclipse_state': self._eclipse_state,
            'degradation_factor': self._degradation_factor,
        })
        return t
