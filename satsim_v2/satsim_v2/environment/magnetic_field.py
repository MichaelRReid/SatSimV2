"""Magnetic field model: simplified IGRF dipole approximation."""

import math
import numpy as np
from ..constants import R_EARTH_m, DEG_TO_RAD


class MagneticFieldModel:
    _B0_T = 3.12e-5
    _TILT_DEG = 11.5
    _TILT_LON_DEG = -72.6

    def __init__(self):
        self._tilt_rad = self._TILT_DEG * DEG_TO_RAD
        self._tilt_lon_rad = self._TILT_LON_DEG * DEG_TO_RAD

    def igrf_dipole(self, lat_deg: float, lon_deg: float, alt_m: float) -> np.ndarray:
        """Return B field vector [Bx, By, Bz] in ECEF (Tesla)."""
        lat_rad = lat_deg * DEG_TO_RAD
        lon_rad = lon_deg * DEG_TO_RAD
        r = R_EARTH_m + alt_m
        ratio = (R_EARTH_m / r) ** 3
        colat_m = math.pi / 2.0 - lat_rad
        delta_lon = lon_rad - self._tilt_lon_rad
        cos_theta_m = (math.cos(colat_m) * math.cos(self._tilt_rad) +
                       math.sin(colat_m) * math.sin(self._tilt_rad) * math.cos(delta_lon))
        theta_m = math.acos(np.clip(cos_theta_m, -1, 1))
        Br = -2.0 * self._B0_T * ratio * math.cos(theta_m)
        Btheta = -self._B0_T * ratio * math.sin(theta_m)
        Bx = -Btheta * math.cos(lat_rad) * math.cos(lon_rad) - Br * math.sin(lat_rad) * math.cos(lon_rad)
        By = -Btheta * math.cos(lat_rad) * math.sin(lon_rad) - Br * math.sin(lat_rad) * math.sin(lon_rad)
        Bz = Btheta * math.sin(lat_rad) - Br * math.cos(lat_rad)
        return np.array([Bx, By, Bz])

    def field_magnitude_T(self, lat_deg: float, lon_deg: float, alt_m: float) -> float:
        return float(np.linalg.norm(self.igrf_dipole(lat_deg, lon_deg, alt_m)))
