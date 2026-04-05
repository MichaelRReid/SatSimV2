"""Tests for orbital propagator."""
import math
import pytest
import numpy as np
from satsim_v2.orbit.propagator import OrbitalPropagator
from satsim_v2.orbit.eclipse import EclipseModel
from satsim_v2.orbit.ground_track import GroundTrack
from satsim_v2.constants import MU_EARTH_m3_s2, TWO_PI, R_EARTH_m

@pytest.fixture
def propagator():
    config = {
        'orbit': {'semi_major_axis_km': 6928.0, 'eccentricity': 0.0001,
                  'inclination_deg': 45.0, 'raan_deg': 0.0,
                  'arg_of_perigee_deg': 0.0, 'true_anomaly_deg': 0.0},
        'propagator': {'method': 'RK4', 'step_size_s': 1.0,
                        'force_models': {'j2': False, 'atmospheric_drag': False,
                                         'solar_radiation_pressure': False}},
    }
    return OrbitalPropagator(config)

def test_orbital_period(propagator):
    """Verify period matches Kepler's third law."""
    sma_m = 6928.0 * 1000.0
    expected_period = TWO_PI * math.sqrt(sma_m**3 / MU_EARTH_m3_s2)
    actual_period = propagator.period_s
    assert abs(actual_period - expected_period) / expected_period < 0.01

def test_two_body_propagation(propagator):
    """Verify two-body propagation conserves energy."""
    state0 = propagator.state_vector()
    r0 = np.linalg.norm(state0[:3])
    v0 = np.linalg.norm(state0[3:6])
    energy0 = v0**2 / 2 - MU_EARTH_m3_s2 / r0

    # Propagate one full orbit
    period = propagator.period_s
    steps = int(period)
    for _ in range(steps):
        propagator.propagate(1.0)

    state1 = propagator.state_vector()
    r1 = np.linalg.norm(state1[:3])
    v1 = np.linalg.norm(state1[3:6])
    energy1 = v1**2 / 2 - MU_EARTH_m3_s2 / r1

    assert abs(energy1 - energy0) / abs(energy0) < 0.001

def test_j2_raan_drift():
    """Verify J2 causes RAAN drift."""
    config = {
        'orbit': {'semi_major_axis_km': 6928.0, 'eccentricity': 0.0001,
                  'inclination_deg': 45.0, 'raan_deg': 0.0,
                  'arg_of_perigee_deg': 0.0, 'true_anomaly_deg': 0.0},
        'propagator': {'method': 'RK4', 'force_models': {'j2': True}},
    }
    prop = OrbitalPropagator(config)
    initial_raan = prop.get_keplerian_elements()['raan_deg']
    # Propagate for 1 orbit
    for _ in range(5677):
        prop.propagate(1.0)
    final_raan = prop.get_keplerian_elements()['raan_deg']
    # J2 should cause RAAN to drift (negative for prograde orbits)
    assert initial_raan != final_raan

def test_eclipse_cylindrical():
    """Test cylindrical shadow model."""
    eclipse = EclipseModel("cylindrical")
    sun_pos = np.array([1.5e11, 0, 0])
    # Satellite on sunlit side
    pos_sunlit = np.array([7e6, 0, 0])
    assert eclipse.shadow_function(pos_sunlit, sun_pos) == 1.0
    # Satellite in shadow
    pos_shadow = np.array([-7e6, 0, 0])
    assert eclipse.shadow_function(pos_shadow, sun_pos) == 0.0

def test_ground_track_ssp():
    """Verify sub-satellite point calculation."""
    pos = np.array([7e6, 0, 0])
    lat, lon = GroundTrack.sub_satellite_point(pos, 0.0)
    assert abs(lat) < 1.0  # Should be near equator
    assert abs(lon) < 1.0  # Should be near prime meridian at t=0
