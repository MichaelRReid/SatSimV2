# Scenarios Guide

## Overview

SatSim_V2 includes 6 pre-built simulation scenarios. Each scenario is a Python module in `scenarios/` with a `run(engine, gs)` function that returns a result dict with pass/fail assertions.

## How to Run

**Interactive CLI:**
```
satsim> scenario list
satsim> scenario run nominal_ops
```

**Pytest (runs all 6 via test_scenarios.py):**
```bash
pytest tests/test_scenarios.py -v
```

**Python API:**
```python
import importlib
from cli.console import create_simulation
from satsim_v2.bus.software_bus import SoftwareBus

SoftwareBus.reset_singleton()
engine, apps, gs = create_simulation()
mod = importlib.import_module('scenarios.nominal_ops')
result = mod.run(engine, gs)
print(result['status'])  # 'PASSED' or 'FAILED'
for a in result['assertions']:
    print(f"{'PASS' if a['passed'] else 'FAIL'} {a['name']}")
```

---

## Scenario 1: Nominal Operations (`nominal_ops`)

**Purpose**: Verify end-to-end EO/IR collection, ATR processing, and data storage under normal conditions.

**Steps**:
1. Power EOIR primary payload through OFF → WARMUP → OPERATIONAL
2. Command imagery collection at Denver, CO (39.74°N, 104.98°W), VISIBLE mode, 3 m GSD, 60 s
3. Verify collection completes with status `COMPLETE`
4. Verify NIIRS rating ≥ 4.0
5. Verify ATR generates at least one `TargetDetectionReport`
6. Verify data was generated (data_size_MB > 0 or storage write count > 0)

**Key assertions**:
- EOIR collection status == `COMPLETE`
- NIIRS >= 4.0
- TargetDetectionReport count >= 1
- Data generated

---

## Scenario 2: Eclipse Power Stress (`eclipse_power_stress`)

**Purpose**: Validate EPS behavior through eclipse entry and exit; confirm battery discharge and heater availability.

**Steps**:
1. Run 10 s in sunlight; record initial SOC and solar power
2. Inject eclipse: `solar_array_mgr.set_eclipse_state(True)`
3. Run 10 s; verify solar power drops to 0 W
4. Verify battery state is `DISCHARGING` or `BALANCED`
5. Run 60 s; verify SOC has decreased
6. Verify survival heaters are available (heater_states dict non-empty)
7. Exit eclipse; verify solar power resumes > 0 W

**Key assertions**:
- Solar power > 0 in sunlight
- Solar power == 0 in eclipse
- Battery discharging in eclipse
- SOC decreases during eclipse
- Survival heaters available
- Solar array resumes after eclipse

---

## Scenario 3: Orbit Raise Maneuver (`orbit_raise_maneuver`)

**Purpose**: Validate propulsion system, maneuver sequencing, and orbit element update after a prograde burn.

**Steps**:
1. Record initial semi-major axis and propellant mass
2. Publish `ManeuverCommand` with delta_v = [10.0, 0.0, 0.0] m/s, start in 2 s
3. Run 20 s through burn
4. Verify at least one `ManeuverStatusReport` published
5. Verify propellant mass decreased (or at minimum did not increase)
6. Verify semi-major axis increased (or within numerical tolerance)
7. Verify `NavigationStatusReport` was generated

**Key assertions**:
- ManeuverStatusReport count >= 1
- Propellant mass decreased >= 0 kg
- Semi-major axis delta > −1 km
- NavigationStatusReport count >= 1

---

## Scenario 4: Multi-Payload Concurrent (`multi_payload_concurrent`)

**Purpose**: Validate that EOIR and SAR payloads can operate simultaneously with correct data volumes and power tracking.

**Steps**:
1. Power both EOIR primary and SAR to OPERATIONAL
2. Command EOIR collection at Denver, 3 m resolution, 60 s
3. Command SAR collection at Denver, 30 s duration
4. Verify both collections complete with status `COMPLETE`
5. Verify EOIR data volume > 0 MB
6. Verify SAR data volume > 0 MB
7. Verify power distribution tracks concurrent loads without crash

**Key assertions**:
- EOIR collection status == `COMPLETE`
- SAR collection status == `COMPLETE`
- EOIR data volume > 0 MB
- SAR data volume > 0 MB
- Power distribution handles concurrent load

---

## Scenario 5: Safe Mode Recovery (`safe_mode_recovery`)

**Purpose**: Validate FDIR hierarchy: CRITICAL fault triggers safe mode, SUN_POINT is commanded, and an OBCP recovery procedure can restore nominal operations.

**Steps**:
1. Run 5 s nominal
2. Inject `FaultReport` with severity=`CRITICAL`, source=`attitude_determination`, code=`SENSOR_FAIL`
3. Run 5 s; verify vehicle mode transitions to `SAFE_MODE`
4. Verify `PointingModeCommand` with mode=`SUN_POINT` was published
5. Verify comms transceiver app is available
6. Upload and execute recovery OBCP (`recover_safe_mode`)
7. Verify `OBCPStatusReport` with state=`COMPLETE`
8. Call `system_fdir.transition_to_nominal()`; verify mode returns to `NOMINAL`

**Key assertions**:
- Vehicle mode == `SAFE_MODE` after fault injection
- SUN_POINT attitude commanded
- Comms available
- Recovery OBCP completes
- Vehicle returns to NOMINAL

---

## Scenario 6: Sensor Fault Recovery (`sensor_fault_recovery`)

**Purpose**: Validate subsystem-level FDIR: a payload sensor fault triggers a CalibrationCommand, primary-to-secondary failover, and vehicle mode degradation.

**Steps**:
1. Run 5 s nominal
2. Inject `FaultReport` with severity=`ERROR`, source=`eoir_primary`, code=`SENSOR_FAIL`
3. Verify `SubsystemFaultReport` generated
4. Verify `CalibrationCommand` issued
5. Transition primary EOIR to standby
6. Activate secondary EOIR (ON → WARMUP → OPERATIONAL)
7. Verify vehicle mode is `DEGRADED` or `SAFE_MODE`

**Key assertions**:
- SubsystemFDIR receives fault (SubsystemFaultReport count >= 1)
- CalibrationCommand issued
- Primary payload to standby
- Secondary payload activated
- Vehicle mode reflects fault (DEGRADED or SAFE_MODE)

---

## Result Format

Every scenario returns:
```python
{
    'scenario_id': 'scenario_name',
    'status': 'PASSED' | 'FAILED',
    'assertions': [
        {
            'name': 'Description of assertion',
            'expected': 'expected value or condition',
            'actual': 'actual value observed',
            'passed': True | False,
        },
        ...
    ]
}
```
