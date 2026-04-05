"""Orbital propagator with RK4 integration and configurable force models."""

import math
import numpy as np
from typing import Optional
from ..constants import MU_EARTH_m3_s2, R_EARTH_m, OMEGA_EARTH_rad_s, PI, TWO_PI, DEG_TO_RAD, RAD_TO_DEG
from .force_models import ForceModels


class OrbitalPropagator:

    def __init__(self, orbit_config: dict, vehicle_config: dict = None):
        orb = orbit_config.get('orbit', orbit_config)
        self._sma_m = orb.get('semi_major_axis_km', 6928.0) * 1000.0
        self._ecc = orb.get('eccentricity', 0.0001)
        self._inc_rad = orb.get('inclination_deg', 45.0) * DEG_TO_RAD
        self._raan_rad = orb.get('raan_deg', 0.0) * DEG_TO_RAD
        self._aop_rad = orb.get('arg_of_perigee_deg', 0.0) * DEG_TO_RAD
        self._ta_rad = orb.get('true_anomaly_deg', 0.0) * DEG_TO_RAD

        # Store initial elements for reset
        self._initial_elements = {
            'sma_m': self._sma_m, 'ecc': self._ecc, 'inc_rad': self._inc_rad,
            'raan_rad': self._raan_rad, 'aop_rad': self._aop_rad, 'ta_rad': self._ta_rad
        }

        # Propagator config
        prop_cfg = orbit_config.get('propagator', {})
        self._method = prop_cfg.get('method', 'RK4')
        self._step_size_s = prop_cfg.get('step_size_s', 1.0)
        force_cfg = prop_cfg.get('force_models', {})

        # Vehicle config for drag/SRP
        self._vehicle_config = vehicle_config or {}

        # Force models
        self._force_models = ForceModels(force_cfg, self._vehicle_config)

        # Convert initial Keplerian to ECI state
        self._state = self._keplerian_to_eci(
            self._sma_m, self._ecc, self._inc_rad,
            self._raan_rad, self._aop_rad, self._ta_rad
        )

        self._elapsed_s = 0.0

    def _keplerian_to_eci(self, a_m, e, i_rad, raan_rad, aop_rad, ta_rad):
        """Convert Keplerian elements to ECI state vector [x,y,z,vx,vy,vz]."""
        p = a_m * (1.0 - e**2)
        r_mag = p / (1.0 + e * math.cos(ta_rad))

        # Position and velocity in perifocal frame
        r_pf = np.array([r_mag * math.cos(ta_rad), r_mag * math.sin(ta_rad), 0.0])
        v_pf_coeff = math.sqrt(MU_EARTH_m3_s2 / p)
        v_pf = np.array([
            -v_pf_coeff * math.sin(ta_rad),
            v_pf_coeff * (e + math.cos(ta_rad)),
            0.0
        ])

        # Rotation matrix from perifocal to ECI
        cos_raan = math.cos(raan_rad)
        sin_raan = math.sin(raan_rad)
        cos_aop = math.cos(aop_rad)
        sin_aop = math.sin(aop_rad)
        cos_i = math.cos(i_rad)
        sin_i = math.sin(i_rad)

        R = np.array([
            [cos_raan*cos_aop - sin_raan*sin_aop*cos_i,
             -cos_raan*sin_aop - sin_raan*cos_aop*cos_i,
             sin_raan*sin_i],
            [sin_raan*cos_aop + cos_raan*sin_aop*cos_i,
             -sin_raan*sin_aop + cos_raan*cos_aop*cos_i,
             -cos_raan*sin_i],
            [sin_aop*sin_i, cos_aop*sin_i, cos_i]
        ])

        r_eci = R @ r_pf
        v_eci = R @ v_pf

        return np.concatenate([r_eci, v_eci])

    def _eci_to_keplerian(self, state):
        """Convert ECI state to Keplerian elements."""
        r_vec = state[:3]
        v_vec = state[3:6]
        r = np.linalg.norm(r_vec)
        v = np.linalg.norm(v_vec)

        h_vec = np.cross(r_vec, v_vec)
        h = np.linalg.norm(h_vec)

        n_vec = np.cross(np.array([0, 0, 1]), h_vec)
        n = np.linalg.norm(n_vec)

        e_vec = ((v**2 - MU_EARTH_m3_s2/r) * r_vec - np.dot(r_vec, v_vec) * v_vec) / MU_EARTH_m3_s2
        ecc = np.linalg.norm(e_vec)

        energy = v**2 / 2 - MU_EARTH_m3_s2 / r
        if abs(1.0 - ecc) > 1e-10:
            a = -MU_EARTH_m3_s2 / (2 * energy)
        else:
            a = float('inf')

        inc = math.acos(np.clip(h_vec[2] / h, -1, 1))

        if n > 1e-10:
            raan = math.acos(np.clip(n_vec[0] / n, -1, 1))
            if n_vec[1] < 0:
                raan = TWO_PI - raan
        else:
            raan = 0.0

        if n > 1e-10 and ecc > 1e-10:
            aop = math.acos(np.clip(np.dot(n_vec, e_vec) / (n * ecc), -1, 1))
            if e_vec[2] < 0:
                aop = TWO_PI - aop
        else:
            aop = 0.0

        if ecc > 1e-10:
            ta = math.acos(np.clip(np.dot(e_vec, r_vec) / (ecc * r), -1, 1))
            if np.dot(r_vec, v_vec) < 0:
                ta = TWO_PI - ta
        else:
            ta = math.acos(np.clip(np.dot(n_vec, r_vec) / (n * r), -1, 1))
            if r_vec[2] < 0:
                ta = TWO_PI - ta

        return {'sma_m': a, 'ecc': ecc, 'inc_rad': inc, 'raan_rad': raan, 'aop_rad': aop, 'ta_rad': ta}

    def state_vector(self):
        """Return [x_m, y_m, z_m, vx_m_s, vy_m_s, vz_m_s] in ECI."""
        return self._state.copy()

    def propagate(self, dt_s: float) -> None:
        """Advance orbit by dt_s using configured integrator."""
        if self._method == 'RK4':
            self._state = self._rk4_step(self._state, self._elapsed_s, dt_s)
        else:
            self._state = self._rk4_step(self._state, self._elapsed_s, dt_s)
        self._elapsed_s += dt_s

    def _derivatives(self, state, t):
        """Compute state derivatives [vx,vy,vz,ax,ay,az]."""
        r_vec = state[:3]
        v_vec = state[3:6]
        accel = self._force_models.acceleration(state, t)
        return np.concatenate([v_vec, accel])

    def _rk4_step(self, state, t, dt):
        """Single RK4 integration step."""
        k1 = self._derivatives(state, t)
        k2 = self._derivatives(state + 0.5 * dt * k1, t + 0.5 * dt)
        k3 = self._derivatives(state + 0.5 * dt * k2, t + 0.5 * dt)
        k4 = self._derivatives(state + dt * k3, t + dt)
        return state + (dt / 6.0) * (k1 + 2*k2 + 2*k3 + k4)

    def get_keplerian_elements(self) -> dict:
        """Return current osculating Keplerian elements."""
        elems = self._eci_to_keplerian(self._state)
        return {
            'semi_major_axis_km': elems['sma_m'] / 1000.0,
            'eccentricity': elems['ecc'],
            'inclination_deg': elems['inc_rad'] * RAD_TO_DEG,
            'raan_deg': elems['raan_rad'] * RAD_TO_DEG,
            'arg_of_perigee_deg': elems['aop_rad'] * RAD_TO_DEG,
            'true_anomaly_deg': elems['ta_rad'] * RAD_TO_DEG,
        }

    def get_lat_lon_alt(self) -> tuple:
        """Return geodetic (lat_deg, lon_deg, alt_m)."""
        ecef = self.get_ecef()
        x, y, z = ecef
        lon_rad = math.atan2(y, x)
        p = math.sqrt(x**2 + y**2)
        lat_rad = math.atan2(z, p)  # simplified spherical
        r = math.sqrt(x**2 + y**2 + z**2)
        alt_m = r - R_EARTH_m
        return lat_rad * RAD_TO_DEG, lon_rad * RAD_TO_DEG, alt_m

    def get_ecef(self) -> np.ndarray:
        """Return [x_m, y_m, z_m] in ECEF."""
        theta = OMEGA_EARTH_rad_s * self._elapsed_s
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)
        x_eci, y_eci, z_eci = self._state[:3]
        x_ecef = cos_t * x_eci + sin_t * y_eci
        y_ecef = -sin_t * x_eci + cos_t * y_eci
        z_ecef = z_eci
        return np.array([x_ecef, y_ecef, z_ecef])

    @property
    def period_s(self) -> float:
        """Orbital period from Kepler's third law."""
        elems = self._eci_to_keplerian(self._state)
        a = elems['sma_m']
        return TWO_PI * math.sqrt(a**3 / MU_EARTH_m3_s2)

    @property
    def elapsed_s(self) -> float:
        return self._elapsed_s

    def reset(self) -> None:
        """Reset to initial conditions."""
        e = self._initial_elements
        self._state = self._keplerian_to_eci(
            e['sma_m'], e['ecc'], e['inc_rad'],
            e['raan_rad'], e['aop_rad'], e['ta_rad']
        )
        self._elapsed_s = 0.0

    def apply_delta_v(self, delta_v_m_s: np.ndarray) -> None:
        """Apply an instantaneous delta-V to the current velocity."""
        self._state[3:6] += delta_v_m_s
