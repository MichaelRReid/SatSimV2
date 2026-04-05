"""Guidance - generates reference quaternion profiles for attitude control."""

import math
import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...constants import DEG_TO_RAD


class Guidance(BaseApp):
    def __init__(self):
        super().__init__("guidance", priority=1)
        self._slew_active = False
        self._slew_start_q = np.array([1.0, 0.0, 0.0, 0.0])
        self._slew_end_q = np.array([1.0, 0.0, 0.0, 0.0])
        self._slew_duration_s = 0.0
        self._slew_elapsed_s = 0.0
        self._max_slew_rate_deg_s = 1.0

    def _on_initialize(self):
        pass

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._slew_active:
            self._slew_elapsed_s += dt_s
            if self._slew_elapsed_s >= self._slew_duration_s:
                self._slew_active = False
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def compute_slew_quaternion(self, current_q, target_q, max_rate_deg_s=1.0):
        """Compute eigenaxis rotation parameters."""
        q_err = self._quat_error(current_q, target_q)
        angle_rad = 2.0 * math.acos(np.clip(abs(q_err[0]), 0, 1))
        angle_deg = angle_rad * 180.0 / math.pi
        duration_s = angle_deg / max_rate_deg_s if max_rate_deg_s > 0 else 0
        return {'angle_deg': angle_deg, 'duration_s': duration_s}

    def compute_target_pointing_quaternion(self, sat_pos_eci, target_lat_deg, target_lon_deg, target_alt_m, t_s):
        """Compute pointing quaternion from target lat/lon."""
        from ...constants import R_EARTH_m, OMEGA_EARTH_rad_s
        target_lat_rad = target_lat_deg * DEG_TO_RAD
        target_lon_rad = target_lon_deg * DEG_TO_RAD
        theta = OMEGA_EARTH_rad_s * t_s
        lon_eci = target_lon_rad - theta
        r_target = R_EARTH_m + target_alt_m
        target_eci = np.array([
            r_target * math.cos(target_lat_rad) * math.cos(lon_eci),
            r_target * math.cos(target_lat_rad) * math.sin(lon_eci),
            r_target * math.sin(target_lat_rad),
        ])
        los = target_eci - sat_pos_eci
        los = los / np.linalg.norm(los)
        z_body = los
        y_body = np.cross(z_body, np.array([0, 0, 1]))
        y_norm = np.linalg.norm(y_body)
        if y_norm < 1e-6:
            y_body = np.cross(z_body, np.array([1, 0, 0]))
        y_body = y_body / np.linalg.norm(y_body)
        x_body = np.cross(y_body, z_body)
        R = np.column_stack([x_body, y_body, z_body])
        return self._rotation_matrix_to_quaternion(R)

    @staticmethod
    def _rotation_matrix_to_quaternion(R):
        tr = R[0, 0] + R[1, 1] + R[2, 2]
        if tr > 0:
            s = 0.5 / math.sqrt(tr + 1.0)
            w = 0.25 / s
            x = (R[2, 1] - R[1, 2]) * s
            y = (R[0, 2] - R[2, 0]) * s
            z = (R[1, 0] - R[0, 1]) * s
        else:
            if R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
                s = 2.0 * math.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2])
                w = (R[2, 1] - R[1, 2]) / s
                x = 0.25 * s
                y = (R[0, 1] + R[1, 0]) / s
                z = (R[0, 2] + R[2, 0]) / s
            elif R[1, 1] > R[2, 2]:
                s = 2.0 * math.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2])
                w = (R[0, 2] - R[2, 0]) / s
                x = (R[0, 1] + R[1, 0]) / s
                y = 0.25 * s
                z = (R[1, 2] + R[2, 1]) / s
            else:
                s = 2.0 * math.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1])
                w = (R[1, 0] - R[0, 1]) / s
                x = (R[0, 2] + R[2, 0]) / s
                y = (R[1, 2] + R[2, 1]) / s
                z = 0.25 * s
        q = np.array([w, x, y, z])
        return q / np.linalg.norm(q)

    @staticmethod
    def _quat_error(q_current, q_target):
        q_inv = np.array([q_current[0], -q_current[1], -q_current[2], -q_current[3]])
        w1, x1, y1, z1 = q_inv
        w2, x2, y2, z2 = q_target
        return np.array([
            w1*w2 - x1*x2 - y1*y2 - z1*z2,
            w1*x2 + x1*w2 + y1*z2 - z1*y2,
            w1*y2 - x1*z2 + y1*w2 + z1*x2,
            w1*z2 + x1*y2 - y1*x2 + z1*w2,
        ])

    def get_telemetry(self):
        t = super().get_telemetry()
        t['slew_active'] = self._slew_active
        return t
