"""Eclipse model: cylindrical and conical shadow approximations."""

import math
import numpy as np
from ..constants import R_EARTH_m, R_SUN_m, AU_m


class EclipseModel:
    """Computes eclipse state for spacecraft."""

    def __init__(self, model_type: str = "cylindrical"):
        self._model_type = model_type

    def is_in_eclipse(self, pos_eci_m: np.ndarray, sun_pos_eci_m: np.ndarray) -> bool:
        """Return True if spacecraft is in Earth's shadow."""
        return self.shadow_function(pos_eci_m, sun_pos_eci_m) < 0.01

    def shadow_function(self, pos_eci_m: np.ndarray, sun_pos_eci_m: np.ndarray) -> float:
        """Return shadow factor: 0.0 = full shadow, 1.0 = full sunlight."""
        if self._model_type == "conical":
            return self._conical_shadow(pos_eci_m, sun_pos_eci_m)
        return self._cylindrical_shadow(pos_eci_m, sun_pos_eci_m)

    def _cylindrical_shadow(self, pos_eci_m: np.ndarray, sun_pos_eci_m: np.ndarray) -> float:
        """Cylindrical shadow model."""
        sun_dir = sun_pos_eci_m / np.linalg.norm(sun_pos_eci_m)
        # Project spacecraft position onto sun direction
        proj = np.dot(pos_eci_m, sun_dir)
        if proj > 0:
            # On sunlit side
            return 1.0
        # Perpendicular distance from Earth-Sun line
        perp = pos_eci_m - proj * sun_dir
        perp_dist = np.linalg.norm(perp)
        if perp_dist < R_EARTH_m:
            return 0.0
        return 1.0

    def _conical_shadow(self, pos_eci_m: np.ndarray, sun_pos_eci_m: np.ndarray) -> float:
        """Conical shadow model with penumbra/umbra."""
        r_sat = np.linalg.norm(pos_eci_m)
        r_sun = np.linalg.norm(sun_pos_eci_m)

        # Apparent angular radii
        theta_sun = math.asin(min(R_SUN_m / r_sun, 1.0))
        theta_earth = math.asin(min(R_EARTH_m / r_sat, 1.0))

        # Angle between satellite-to-sun and satellite-to-earth-center
        sat_to_sun = sun_pos_eci_m - pos_eci_m
        sat_to_earth = -pos_eci_m
        cos_angle = np.dot(sat_to_sun, sat_to_earth) / (np.linalg.norm(sat_to_sun) * np.linalg.norm(sat_to_earth))
        cos_angle = np.clip(cos_angle, -1, 1)
        angle = math.acos(cos_angle)

        # Check if in shadow cone
        if angle > theta_earth + theta_sun:
            return 1.0  # Full sunlight
        elif angle < theta_earth - theta_sun:
            return 0.0  # Full umbra
        else:
            # Penumbra region: linear interpolation
            return (angle - (theta_earth - theta_sun)) / (2 * theta_sun)

    def next_eclipse_entry(self, propagator, t_s: float, max_search_s: float = 7200.0,
                           sun_model=None) -> tuple:
        """Find next eclipse entry and exit times.
        Returns (entry_met_s, exit_met_s) or (None, None)."""
        from .propagator import OrbitalPropagator
        dt = 10.0  # search step
        in_eclipse_now = False
        entry_met = None
        exit_met = None

        current_t = t_s
        while current_t < t_s + max_search_s:
            # Get approximate sun position
            if sun_model:
                sun_pos = sun_model.sun_position_eci_m(current_t)
            else:
                # Default: sun along +x axis (simplified)
                angle = 2 * math.pi * current_t / (365.25 * 86400)
                sun_dist = AU_m
                sun_pos = np.array([sun_dist * math.cos(angle), sun_dist * math.sin(angle), 0.0])

            state = propagator.state_vector()
            pos = state[:3]
            eclipsed = self.is_in_eclipse(pos, sun_pos)

            if not in_eclipse_now and eclipsed:
                entry_met = current_t
                in_eclipse_now = True
            elif in_eclipse_now and not eclipsed:
                exit_met = current_t
                return (entry_met, exit_met)

            current_t += dt

        if entry_met is not None:
            return (entry_met, t_s + max_search_s)
        return (None, None)
