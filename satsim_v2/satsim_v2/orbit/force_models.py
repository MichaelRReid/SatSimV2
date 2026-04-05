"""Configurable force models for orbital propagation."""

import math
import numpy as np
from ..constants import MU_EARTH_m3_s2, R_EARTH_m, J2, J3, SOLAR_CONSTANT_W_m2, C_LIGHT_m_s


class ForceModels:
    """Computes total acceleration from all enabled force models."""

    def __init__(self, force_config: dict, vehicle_config: dict = None):
        self._cfg = force_config
        self._vehicle = vehicle_config or {}
        self._j2_enabled = force_config.get('j2', True)
        self._j3_enabled = force_config.get('j3', False)
        self._drag_enabled = force_config.get('atmospheric_drag', False)
        self._srp_enabled = force_config.get('solar_radiation_pressure', False)

        # Vehicle properties for drag and SRP
        self._Cd = self._vehicle.get('drag_coefficient', 2.2)
        self._area_m2 = self._vehicle.get('cross_section_area_m2', 2.5)
        self._mass_kg = self._vehicle.get('mass_kg', 450.0)
        self._Cr = self._vehicle.get('solar_reflectivity', 0.3)

    def acceleration(self, state: np.ndarray, t_s: float) -> np.ndarray:
        """Return total acceleration [ax,ay,az] in m/s^2 in ECI."""
        r_vec = state[:3]
        v_vec = state[3:6]
        r = np.linalg.norm(r_vec)

        # Two-body gravity (always on)
        a_total = -MU_EARTH_m3_s2 / r**3 * r_vec

        # J2 perturbation
        if self._j2_enabled:
            a_total += self._j2_acceleration(r_vec, r)

        # J3 perturbation
        if self._j3_enabled:
            a_total += self._j3_acceleration(r_vec, r)

        # Atmospheric drag
        if self._drag_enabled:
            a_total += self._drag_acceleration(r_vec, v_vec, r)

        # Solar radiation pressure
        if self._srp_enabled:
            a_total += self._srp_acceleration(r_vec, r, t_s)

        return a_total

    def _j2_acceleration(self, r_vec: np.ndarray, r: float) -> np.ndarray:
        """J2 perturbation acceleration in ECI."""
        x, y, z = r_vec
        r2 = r * r
        r5 = r**5
        coeff = 1.5 * J2 * MU_EARTH_m3_s2 * R_EARTH_m**2 / r5
        z2_r2 = (z / r)**2

        ax = coeff * x * (5 * z2_r2 - 1)
        ay = coeff * y * (5 * z2_r2 - 1)
        az = coeff * z * (5 * z2_r2 - 3)
        return np.array([ax, ay, az])

    def _j3_acceleration(self, r_vec: np.ndarray, r: float) -> np.ndarray:
        """J3 perturbation acceleration in ECI (simplified)."""
        x, y, z = r_vec
        r7 = r**7
        coeff = 2.5 * J3 * MU_EARTH_m3_s2 * R_EARTH_m**3 / r7
        z_r = z / r
        ax = coeff * x * (7 * z_r**3 - 3 * z_r)
        ay = coeff * y * (7 * z_r**3 - 3 * z_r)
        az = coeff * (35 * z_r**4 / 5 - 6 * z_r**2 + 0.6) * r
        return np.array([ax, ay, az])

    def _drag_acceleration(self, r_vec: np.ndarray, v_vec: np.ndarray, r: float) -> np.ndarray:
        """Atmospheric drag acceleration."""
        alt_m = r - R_EARTH_m
        if alt_m < 0 or alt_m > 2000e3:
            return np.zeros(3)

        # Simplified exponential atmosphere model
        rho = self._atmospheric_density(alt_m)

        # Velocity relative to atmosphere (co-rotating with Earth)
        from ..constants import OMEGA_EARTH_rad_s
        omega_vec = np.array([0, 0, OMEGA_EARTH_rad_s])
        v_rel = v_vec - np.cross(omega_vec, r_vec)
        v_rel_mag = np.linalg.norm(v_rel)

        if v_rel_mag < 1e-6:
            return np.zeros(3)

        # a_drag = -0.5 * rho * Cd * A/m * v_rel^2 * v_hat
        coeff = -0.5 * rho * self._Cd * self._area_m2 / self._mass_kg * v_rel_mag
        return coeff * v_rel

    def _srp_acceleration(self, r_vec: np.ndarray, r: float, t_s: float) -> np.ndarray:
        """Solar radiation pressure acceleration (simplified)."""
        # Simplified: assume sun in +x direction at t=0, rotating
        sun_angle = 2 * math.pi * t_s / (365.25 * 86400)
        sun_dir = np.array([math.cos(sun_angle), math.sin(sun_angle), 0.0])

        # Check eclipse (simplified)
        dot = np.dot(r_vec, sun_dir) / r
        if dot < 0:
            perp = r_vec - dot * r * sun_dir
            if np.linalg.norm(perp) < R_EARTH_m:
                return np.zeros(3)

        P = SOLAR_CONSTANT_W_m2 / C_LIGHT_m_s  # radiation pressure at 1 AU
        coeff = -P * (1 + self._Cr) * self._area_m2 / self._mass_kg
        return coeff * sun_dir

    @staticmethod
    def _atmospheric_density(alt_m: float) -> float:
        """Simplified exponential atmosphere density model (kg/m^3)."""
        # Reference altitudes and densities (NRLMSISE-00 simplified)
        table = [
            (0, 1.225, 8500),
            (100e3, 5.297e-7, 5800),
            (150e3, 2.070e-9, 26000),
            (200e3, 2.789e-10, 37800),
            (250e3, 7.248e-11, 45500),
            (300e3, 2.418e-11, 53600),
            (350e3, 9.518e-12, 53500),
            (400e3, 3.725e-12, 58500),
            (450e3, 1.585e-12, 60000),
            (500e3, 6.967e-13, 63800),
            (550e3, 3.614e-13, 62200),
            (600e3, 1.170e-13, 71600),
            (700e3, 3.614e-14, 88700),
            (800e3, 1.170e-14, 124700),
            (1000e3, 3.561e-15, 181000),
            (1500e3, 3.0e-16, 268000),
            (2000e3, 1.0e-17, 400000),
        ]

        if alt_m <= 0:
            return table[0][1]
        if alt_m >= 2000e3:
            return 0.0

        for i in range(len(table) - 1):
            if table[i][0] <= alt_m < table[i+1][0]:
                h0, rho0, H = table[i]
                return rho0 * math.exp(-(alt_m - h0) / H)

        return 0.0
