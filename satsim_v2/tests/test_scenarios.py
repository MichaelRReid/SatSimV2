"""Tests for all scenarios."""
import pytest
import sys
import os
from satsim_v2.bus.software_bus import SoftwareBus

# Add scenarios to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def create_sim():
    SoftwareBus.reset_singleton()
    from cli.console import create_simulation
    engine, apps, gs = create_simulation()
    for _ in range(3):
        engine.tick()
    return engine, apps, gs

@pytest.fixture(autouse=True)
def reset_bus():
    SoftwareBus.reset_singleton()
    yield
    SoftwareBus.reset_singleton()

def test_nominal_ops():
    engine, apps, gs = create_sim()
    from scenarios.nominal_ops import run
    result = run(engine, gs)
    assert result['status'] == 'PASSED', f"Failed assertions: {[a for a in result['assertions'] if not a['passed']]}"

def test_eclipse_power_stress():
    engine, apps, gs = create_sim()
    from scenarios.eclipse_power_stress import run
    result = run(engine, gs)
    assert result['status'] == 'PASSED', f"Failed assertions: {[a for a in result['assertions'] if not a['passed']]}"

def test_sensor_fault_recovery():
    engine, apps, gs = create_sim()
    from scenarios.sensor_fault_recovery import run
    result = run(engine, gs)
    assert result['status'] == 'PASSED', f"Failed assertions: {[a for a in result['assertions'] if not a['passed']]}"

def test_orbit_raise_maneuver():
    engine, apps, gs = create_sim()
    from scenarios.orbit_raise_maneuver import run
    result = run(engine, gs)
    assert result['status'] == 'PASSED', f"Failed assertions: {[a for a in result['assertions'] if not a['passed']]}"

def test_multi_payload_concurrent():
    engine, apps, gs = create_sim()
    from scenarios.multi_payload_concurrent import run
    result = run(engine, gs)
    assert result['status'] == 'PASSED', f"Failed assertions: {[a for a in result['assertions'] if not a['passed']]}"

def test_safe_mode_recovery():
    engine, apps, gs = create_sim()
    from scenarios.safe_mode_recovery import run
    result = run(engine, gs)
    assert result['status'] == 'PASSED', f"Failed assertions: {[a for a in result['assertions'] if not a['passed']]}"
