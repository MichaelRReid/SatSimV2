"""Atmosphere model: NRLMSISE-00 simplified exponential density model."""

import math


class AtmosphereModel:
    """Simplified NRLMSISE-00 exponential atmosphere model."""

    _DENSITY_TABLE = [
        (0.0, 1.225, 8500.0),
        (50e3, 1.027e-3, 7400.0),
        (100e3, 5.297e-7, 5800.0),
        (150e3, 2.070e-9, 26000.0),
        (200e3, 2.789e-10, 37800.0),
        (250e3, 7.248e-11, 45500.0),
        (300e3, 2.418e-11, 53600.0),
        (350e3, 9.518e-12, 53500.0),
        (400e3, 3.725e-12, 58500.0),
        (450e3, 1.585e-12, 60000.0),
        (500e3, 6.967e-13, 63800.0),
        (550e3, 3.614e-13, 62200.0),
        (600e3, 1.170e-13, 71600.0),
        (700e3, 3.614e-14, 88700.0),
        (800e3, 1.170e-14, 124700.0),
        (1000e3, 3.561e-15, 181000.0),
        (1500e3, 3.0e-16, 268000.0),
        (2000e3, 1.0e-17, 400000.0),
    ]

    def density_kg_m3(self, alt_m: float) -> float:
        if alt_m <= 0:
            return self._DENSITY_TABLE[0][1]
        if alt_m >= 2000e3:
            return 0.0
        for i in range(len(self._DENSITY_TABLE) - 1):
            h0, rho0, H = self._DENSITY_TABLE[i]
            h1 = self._DENSITY_TABLE[i + 1][0]
            if h0 <= alt_m < h1:
                return rho0 * math.exp(-(alt_m - h0) / H)
        return 0.0

    def scale_height_m(self, alt_m: float) -> float:
        if alt_m <= 0:
            return self._DENSITY_TABLE[0][2]
        for i in range(len(self._DENSITY_TABLE) - 1):
            if self._DENSITY_TABLE[i][0] <= alt_m < self._DENSITY_TABLE[i + 1][0]:
                return self._DENSITY_TABLE[i][2]
        return self._DENSITY_TABLE[-1][2]
