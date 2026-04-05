"""Attitude Control - PID controller with reaction wheel allocation."""

import math
import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import AttitudeStateReport, PointingModeCommand
from ...constants import DEG_TO_RAD, RAD_TO_DEG


class AttitudeControl(BaseApp):
    def __init__(self):
        super().__init__("attitude_control", priority=1)
        self._kp = np.array([0.8, 0.8, 0.6])
        self._ki = np.array([0.02, 0.02, 0.015])
        self._kd = np.array([5.0, 5.0, 3.5])
        self._max_torque_Nm = np.array([0.05, 0.05, 0.03])
        self._integral_error = np.zeros(3)
        self._prev_error = np.zeros(3)
        self._wheel_speeds_rpm = np.zeros(4)
        self._max_wheel_speed_rpm = 6000.0
        self._wheel_inertia_kg_m2 = 0.004
        self._max_wheel_torque_Nm = 0.12
        self._control_mode = "NADIR_POINT"
        self._target_quaternion = np.array([1.0, 0.0, 0.0, 0.0])
        self._current_quaternion = np.array([1.0, 0.0, 0.0, 0.0])
        self._torque_command_Nm = np.zeros(3)
        self._pointing_deadband_deg = 0.05
        self._moi_kg_m2 = np.array([120.0, 130.0, 80.0])

    def _on_initialize(self):
        gnc_cfg = self._config.get('gnc', {})
        ac_cfg = gnc_cfg.get('attitude_control', {})
        self._kp = np.array(ac_cfg.get('kp', [0.8, 0.8, 0.6]))
        self._ki = np.array(ac_cfg.get('ki', [0.02, 0.02, 0.015]))
        self._kd = np.array(ac_cfg.get('kd', [5.0, 5.0, 3.5]))
        self._max_torque_Nm = np.array(ac_cfg.get('max_torque_Nm', [0.05, 0.05, 0.03]))
        self._pointing_deadband_deg = ac_cfg.get('pointing_deadband_deg', 0.05)
        rw_cfg = gnc_cfg.get('reaction_wheels', {})
        self._max_wheel_speed_rpm = rw_cfg.get('max_speed_rpm', 6000)
        self._wheel_inertia_kg_m2 = rw_cfg.get('wheel_inertia_kg_m2', 0.004)
        self._max_wheel_torque_Nm = rw_cfg.get('max_torque_Nm', 0.12)
        vehicle_cfg = self._config.get('vehicle', {})
        if isinstance(vehicle_cfg, dict):
            v = vehicle_cfg.get('vehicle', vehicle_cfg)
            self._moi_kg_m2 = np.array(v.get('moi_kg_m2', [120.0, 130.0, 80.0]))
        self._subscribe("AttitudeStateReport", self._handle_attitude)
        self._subscribe("PointingModeCommand", self._handle_mode_cmd)
        self._subscribe("SlewCommand", self._handle_slew_cmd)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        error_q = self._compute_error_quaternion()
        error_angle = np.array(error_q[1:4]) * 2.0  # small angle approx
        self._integral_error += error_angle * dt_s
        self._integral_error = np.clip(self._integral_error, -0.5, 0.5)
        derivative = (error_angle - self._prev_error) / max(dt_s, 1e-6)
        self._prev_error = error_angle.copy()
        torque = -(self._kp * error_angle + self._ki * self._integral_error + self._kd * derivative)
        torque = np.clip(torque, -self._max_torque_Nm, self._max_torque_Nm)
        self._torque_command_Nm = torque
        # Update wheel speeds (simplified: torque changes wheel momentum)
        for i in range(min(3, len(self._wheel_speeds_rpm))):
            dw = torque[i] / self._wheel_inertia_kg_m2 * dt_s * (60.0 / (2 * math.pi))
            self._wheel_speeds_rpm[i] += dw
            self._wheel_speeds_rpm[i] = np.clip(self._wheel_speeds_rpm[i],
                                                 -self._max_wheel_speed_rpm,
                                                 self._max_wheel_speed_rpm)
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _compute_error_quaternion(self):
        q_cur = self._current_quaternion
        q_tgt = self._target_quaternion
        q_cur_inv = np.array([q_cur[0], -q_cur[1], -q_cur[2], -q_cur[3]])
        return self._quat_multiply(q_cur_inv, q_tgt)

    @staticmethod
    def _quat_multiply(q1, q2):
        w1, x1, y1, z1 = q1
        w2, x2, y2, z2 = q2
        return np.array([
            w1*w2 - x1*x2 - y1*y2 - z1*z2,
            w1*x2 + x1*w2 + y1*z2 - z1*y2,
            w1*y2 - x1*z2 + y1*w2 + z1*x2,
            w1*z2 + x1*y2 - y1*x2 + z1*w2,
        ])

    def _handle_attitude(self, msg):
        if hasattr(msg, 'quaternion'):
            self._current_quaternion = np.array(msg.quaternion)

    def _handle_mode_cmd(self, msg):
        if hasattr(msg, 'mode'):
            self._control_mode = msg.mode
            if msg.mode == "SUN_POINT":
                self._target_quaternion = np.array([1.0, 0.0, 0.0, 0.0])

    def _handle_slew_cmd(self, msg):
        if hasattr(msg, 'target_quaternion'):
            self._target_quaternion = np.array(msg.target_quaternion)
            self._control_mode = "SLEW"

    def set_target_quaternion(self, q):
        self._target_quaternion = np.array(q)

    @property
    def wheel_speeds_rpm(self):
        return self._wheel_speeds_rpm.copy()

    @property
    def control_mode(self):
        return self._control_mode

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({
            'control_mode': self._control_mode,
            'target_quaternion': self._target_quaternion.tolist(),
            'wheel_speeds_rpm': self._wheel_speeds_rpm.tolist(),
            'torque_command_Nm': self._torque_command_Nm.tolist(),
        })
        return t
