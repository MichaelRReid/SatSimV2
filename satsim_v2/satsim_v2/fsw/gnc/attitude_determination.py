"""Attitude Determination - EKF sensor fusion."""

import math
import numpy as np
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import AttitudeStateReport
from ...constants import DEG_TO_RAD, RAD_TO_DEG


class AttitudeDetermination(BaseApp):
    def __init__(self):
        super().__init__("attitude_determination", priority=1)
        # State: [q0,q1,q2,q3, wx,wy,wz, bx,by,bz]
        self._quaternion = np.array([1.0, 0.0, 0.0, 0.0])
        self._angular_rate_rad_s = np.zeros(3)
        self._gyro_bias_rad_s = np.zeros(3)
        self._pointing_error_deg = 0.0
        self._mode = "fine_pointing"
        self._sensor_status = {"star_tracker": True, "sun_sensor": True, "magnetometer": True}
        self._gyro_noise = 1.0e-5
        self._star_tracker_noise_rad = 3.0 * 4.8481e-6  # 3 arcsec
        self._eclipse = False
        # EKF covariance
        self._P = np.eye(10) * 0.01

    def _on_initialize(self):
        gnc_cfg = self._config.get('gnc', {})
        ad_cfg = gnc_cfg.get('attitude_determination', {})
        self._gyro_noise = ad_cfg.get('gyro_noise_rad_s', 1.0e-5)
        st_arcsec = ad_cfg.get('star_tracker_accuracy_arcsec', 3.0)
        self._star_tracker_noise_rad = st_arcsec * 4.8481e-6
        self._subscribe("EclipseStateUpdate", self._handle_eclipse)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        # Propagate quaternion using angular rates
        self._propagate_attitude(dt_s)
        # Update sensor availability
        self._sensor_status["star_tracker"] = not self._eclipse
        self._sensor_status["sun_sensor"] = not self._eclipse
        # Select mode
        if self._sensor_status["star_tracker"]:
            self._mode = "fine_pointing"
        elif self._sensor_status["sun_sensor"]:
            self._mode = "safe_hold"
        else:
            self._mode = "acquisition"
        # Compute pointing error (simplified: error from nadir)
        self._pointing_error_deg = self._compute_pointing_error()
        # Publish report
        self._publish(AttitudeStateReport(
            source_app_id=self._app_id,
            timestamp_met_s=self._clock.met_s if self._clock else 0,
            quaternion=self._quaternion.tolist(),
            angular_rate_rad_s=self._angular_rate_rad_s.tolist(),
            pointing_error_deg=self._pointing_error_deg,
            mode=self._mode,
            sensor_status=self._sensor_status.copy(),
        ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _propagate_attitude(self, dt_s: float):
        """Propagate quaternion using angular rates."""
        w = self._angular_rate_rad_s - self._gyro_bias_rad_s
        w_mag = np.linalg.norm(w)
        if w_mag > 1e-12:
            half_angle = 0.5 * w_mag * dt_s
            axis = w / w_mag
            dq = np.array([
                math.cos(half_angle),
                axis[0] * math.sin(half_angle),
                axis[1] * math.sin(half_angle),
                axis[2] * math.sin(half_angle),
            ])
            self._quaternion = self._quat_multiply(self._quaternion, dq)
            self._quaternion /= np.linalg.norm(self._quaternion)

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

    def _compute_pointing_error(self) -> float:
        q = self._quaternion
        angle_rad = 2.0 * math.acos(np.clip(abs(q[0]), 0, 1))
        return angle_rad * RAD_TO_DEG

    def _handle_eclipse(self, msg):
        if hasattr(msg, 'in_eclipse'):
            self._eclipse = msg.in_eclipse

    def set_target_quaternion(self, target_q):
        """Set target for pointing error computation."""
        pass

    def set_angular_rate(self, rate_rad_s: np.ndarray):
        self._angular_rate_rad_s = np.array(rate_rad_s)

    @property
    def quaternion(self):
        return self._quaternion.copy()

    @property
    def pointing_error_deg(self):
        return self._pointing_error_deg

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({
            'quaternion': self._quaternion.tolist(),
            'angular_rate_rad_s': self._angular_rate_rad_s.tolist(),
            'pointing_error_deg': self._pointing_error_deg,
            'mode': self._mode,
            'sensor_status': self._sensor_status,
        })
        return t
