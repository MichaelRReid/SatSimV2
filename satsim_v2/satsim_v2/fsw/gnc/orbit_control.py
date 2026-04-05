"""Orbit Control - maneuver execution and delta-V bookkeeping."""

import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import ManeuverStatusReport, ManeuverCommand, ThrusterFireCommand
from ...constants import G0_m_s2


class OrbitControl(BaseApp):
    def __init__(self):
        super().__init__("orbit_control", priority=1)
        self._active_maneuver = None
        self._delta_v_consumed_m_s = 0.0
        self._propellant_used_kg = 0.0
        self._maneuver_count = 0
        self._propagator = None

    def _on_initialize(self):
        self._subscribe("ManeuverCommand", self._handle_maneuver)

    def set_propagator(self, propagator):
        self._propagator = propagator

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._active_maneuver:
            self._execute_maneuver(dt_s)
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_maneuver(self, msg):
        self._active_maneuver = {
            'delta_v_m_s': np.array(msg.delta_v_m_s),
            'burn_start_met_s': msg.burn_start_met_s,
            'burn_duration_s': msg.burn_duration_s,
            'elapsed_s': 0.0,
            'status': 'PLANNED',
            'id': self._maneuver_count,
        }
        self._maneuver_count += 1

    def _execute_maneuver(self, dt_s: float):
        m = self._active_maneuver
        met = self._clock.met_s if self._clock else 0
        if met < m['burn_start_met_s']:
            return
        if m['status'] == 'PLANNED':
            m['status'] = 'BURNING'
        if m['status'] == 'BURNING':
            m['elapsed_s'] += dt_s
            fraction = min(dt_s / m['burn_duration_s'], 1.0)
            dv_step = m['delta_v_m_s'] * fraction
            if self._propagator:
                self._propagator.apply_delta_v(dv_step)
            self._delta_v_consumed_m_s += np.linalg.norm(dv_step)
            if m['elapsed_s'] >= m['burn_duration_s']:
                m['status'] = 'COMPLETE'
                self._publish(ManeuverStatusReport(
                    source_app_id=self._app_id,
                    timestamp_met_s=met,
                    maneuver_id=str(m['id']),
                    status='COMPLETE',
                    delta_v_achieved_m_s=float(np.linalg.norm(m['delta_v_m_s'])),
                    propellant_used_kg=self._propellant_used_kg,
                ))
                self._active_maneuver = None

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({
            'delta_v_consumed_m_s': self._delta_v_consumed_m_s,
            'active_maneuver': self._active_maneuver is not None,
        })
        return t
