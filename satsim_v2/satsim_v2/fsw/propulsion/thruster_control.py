"""Thruster Control - manages thruster firing commands."""
import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import ThrusterReport
from ...constants import G0_m_s2

class ThrusterControl(BaseApp):
    def __init__(self):
        super().__init__("thruster_control", priority=2)
        self._thrusters = {}
        self._active_fires = []

    def _on_initialize(self):
        prop_cfg = self._config.get('propulsion', {})
        for thr in prop_cfg.get('thrusters', []):
            self._thrusters[thr['id']] = {
                'thrust_N': thr.get('thrust_N', 1.0), 'isp_s': thr.get('isp_s', 220.0),
                'min_pulse_ms': thr.get('min_pulse_ms', 20), 'max_duty_cycle': thr.get('max_duty_cycle', 0.8),
                'axis': np.array(thr.get('axis_body_frame', [1,0,0])),
                'state': 'IDLE', 'total_impulse_Ns': 0.0, 'total_prop_kg': 0.0,
            }
        self._subscribe("ThrusterFireCommand", self._handle_fire)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        remaining = []
        for fire in self._active_fires:
            fire['elapsed_ms'] += dt_s * 1000
            if fire['elapsed_ms'] < fire['duration_ms']:
                remaining.append(fire)
            else:
                thr = self._thrusters.get(fire['thruster_id'])
                if thr:
                    thr['state'] = 'IDLE'
        self._active_fires = remaining
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_fire(self, msg):
        tid, dur_ms = msg.thruster_id, msg.duration_ms
        if tid not in self._thrusters:
            return
        thr = self._thrusters[tid]
        if dur_ms < thr['min_pulse_ms']:
            return
        impulse_Ns = thr['thrust_N'] * (dur_ms / 1000.0)
        prop_kg = impulse_Ns / (thr['isp_s'] * G0_m_s2)
        thr['total_impulse_Ns'] += impulse_Ns
        thr['total_prop_kg'] += prop_kg
        thr['state'] = 'FIRING'
        self._active_fires.append({'thruster_id': tid, 'duration_ms': dur_ms, 'elapsed_ms': 0})
        met = self._clock.met_s if self._clock else 0
        self._publish(ThrusterReport(
            source_app_id=self._app_id, timestamp_met_s=met,
            thruster_id=tid, state='FIRING', impulse_Ns=impulse_Ns, prop_consumed_kg=prop_kg,
        ))

    def get_telemetry(self):
        t = super().get_telemetry()
        t['thrusters'] = {tid: {'state': th['state'], 'impulse_Ns': th['total_impulse_Ns']}
                          for tid, th in self._thrusters.items()}
        return t
