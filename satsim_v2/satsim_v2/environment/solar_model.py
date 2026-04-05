"""Solar model: sun position, solar flux, panel power calculations."""

import math
import numpy as np
from ..constants import (AU_m, SOLAR_CONSTANT_W_m2, DEG_TO_RAD, RAD_TO_DEG,
                         TWO_PI, T_ZERO_K)


class SolarModel:
    """Models sun position, irradiance, and solar panel power output."""

    def __init__(self):
        self._current_met_s = 0.0

    def update(self, met_s: float) -> None:
        self._current_met_s = met_s

    def sun_position_eci_m(self, met_s: float) -> np.ndarray:
        """Return ECI sun position using simplified solar ephemeris (~1 deg accuracy)."""
        days_from_j2000 = 9497.0 + met_s / 86400.0
        M_deg = 357.5291 + 0.98560028 * days_from_j2000
        M_rad = math.radians(M_deg % 360.0)
        C_rad = (1.9148 * math.sin(M_rad) + 0.02 * math.sin(2*M_rad)) * DEG_TO_RAD
        lambda_sun_rad = math.radians((280.4665 + 0.98564736 * days_from_j2000) % 360.0) + C_rad
        epsilon_rad = 23.4393 * DEG_TO_RAD
        r_AU = 1.00014 - 0.01671 * math.cos(M_rad) - 0.00014 * math.cos(2*M_rad)
        r_m = r_AU * AU_m
        x = r_m * math.cos(lambda_sun_rad)
        y = r_m * math.sin(lambda_sun_rad) * math.cos(epsilon_rad)
        z = r_m * math.sin(lambda_sun_rad) * math.sin(epsilon_rad)
        return np.array([x, y, z])

    def solar_flux_W_m2(self, pos_eci_m: np.ndarray, met_s: float) -> float:
        """Return irradiance at spacecraft, accounting for 1/r^2."""
        sun_pos = self.sun_position_eci_m(met_s)
        sat_to_sun = sun_pos - pos_eci_m
        dist_m = np.linalg.norm(sat_to_sun)
        return SOLAR_CONSTANT_W_m2 * (AU_m / dist_m) ** 2

    @staticmethod
    def incidence_angle_deg(normal_vector_eci: np.ndarray, sun_pos_eci: np.ndarray) -> float:
        """Return angle between surface normal and sun vector."""
        sun_dir = sun_pos_eci / np.linalg.norm(sun_pos_eci)
        normal = normal_vector_eci / np.linalg.norm(normal_vector_eci)
        cos_angle = np.clip(np.dot(normal, sun_dir), -1.0, 1.0)
        return math.acos(cos_angle) * RAD_TO_DEG

    @staticmethod
    def panel_power_W(area_m2: float, efficiency: float, normal_eci: np.ndarray,
                      sun_pos_eci: np.ndarray, temperature_K: float,
                      temp_coeff: float, shadow_factor: float = 1.0) -> float:
        """Return solar panel power output with temperature derating."""
        if shadow_factor < 0.01:
            return 0.0
        sun_dir = sun_pos_eci / np.linalg.norm(sun_pos_eci)
        normal = normal_eci / np.linalg.norm(normal_eci)
        cos_incidence = np.dot(normal, sun_dir)
        if cos_incidence <= 0:
            return 0.0
        power_W = SOLAR_CONSTANT_W_m2 * area_m2 * efficiency * cos_incidence * shadow_factor
        temp_ref_K = T_ZERO_K + 25.0
        delta_T_K = temperature_K - temp_ref_K
        temp_factor = max(0.0, 1.0 + temp_coeff * delta_T_K)
        return power_W * temp_factor
