"""Orbit Determination - propagates orbit state with GPS-aided updates."""

import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import NavigationStatusReport


class OrbitDetermination(BaseApp):
    def __init__(self):
        super().__init__("orbit_determination", priority=1)
        self._position_eci_m = np.zeros(3)
        self._velocity_eci_m_s = np.zeros(3)
        self._lat_deg = 0.0
        self._lon_deg = 0.0
        self._alt_m = 0.0
        self._eclipse_status = False
        self._report_interval_s = 10.0
        self._last_report_met_s = 0.0
        self._propagator = None

    def _on_initialize(self):
        pass

    def set_propagator(self, propagator):
        self._propagator = propagator

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._propagator:
            state = self._propagator.state_vector()
            self._position_eci_m = state[:3]
            self._velocity_eci_m_s = state[3:6]
            self._lat_deg, self._lon_deg, self._alt_m = self._propagator.get_lat_lon_alt()
        met = self._clock.met_s if self._clock else 0
        if met - self._last_report_met_s >= self._report_interval_s:
            self._publish(NavigationStatusReport(
                source_app_id=self._app_id,
                timestamp_met_s=met,
                position_eci_m=self._position_eci_m.tolist(),
                velocity_eci_m_s=self._velocity_eci_m_s.tolist(),
                lat_deg=self._lat_deg,
                lon_deg=self._lon_deg,
                alt_m=self._alt_m,
                eclipse_status=self._eclipse_status,
                next_contact_met_s=0.0,
                next_eclipse_entry_met_s=0.0,
                next_eclipse_exit_met_s=0.0,
            ))
            self._last_report_met_s = met
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({
            'position_eci_m': self._position_eci_m.tolist(),
            'velocity_eci_m_s': self._velocity_eci_m_s.tolist(),
            'lat_deg': self._lat_deg, 'lon_deg': self._lon_deg, 'alt_m': self._alt_m,
            'eclipse_status': self._eclipse_status,
        })
        return t
