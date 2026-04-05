# Configuration Guide

## Overview

All SatSim_V2 parameters are defined in YAML files under `config/`. The `SimulationEngine` loads all files at startup. File keys map to subsystem names (`orbit`, `eps`, `gnc`, etc.). Payload configs live in `config/payloads/`.

```python
engine = SimulationEngine('config/')
engine.config['orbit']    # orbit.yaml contents
engine.config['eps']      # eps.yaml contents
engine.config['payloads']['eoir_primary']  # payloads/eoir_primary.yaml
```

Runtime reload: `engine.load_config(config_dir)` or CLI `config reload`.

---

## config/vehicle.yaml

Top-level spacecraft physical properties.

```yaml
vehicle:
  name: "SatSim-V2 Reference Vehicle"
  id: "SSV2-001"
  mass_kg: 450.0               # wet mass
  dry_mass_kg: 420.0
  moi_kg_m2: [120.0, 130.0, 80.0]  # principal moments of inertia (x,y,z)
  drag_coefficient: 2.2         # Cd for drag computation
  cross_section_area_m2: 2.5    # frontal area for drag and SRP
  solar_reflectivity: 0.3       # Cr for SRP

mission:
  epoch_utc: "2026-01-01T00:00:00Z"  # simulation start time
  design_life_years: 5.0
  orbit_type: "LEO"
```

---

## config/orbit.yaml

Initial orbital elements and propagator settings.

```yaml
orbit:
  semi_major_axis_km: 6928.0    # ~550 km altitude
  eccentricity: 0.0001
  inclination_deg: 45.0
  raan_deg: 0.0
  arg_of_perigee_deg: 0.0
  true_anomaly_deg: 0.0

propagator:
  method: "RK4"                 # integration method
  step_size_s: 1.0              # simulation time step (s)
  force_models:
    j2: true                    # Earth oblateness
    j3: false                   # pear-shape asymmetry
    atmospheric_drag: true      # aero drag (requires vehicle.mass_kg etc.)
    solar_radiation_pressure: true
    third_body_moon: false
    third_body_sun: false
```

---

## config/eps.yaml

Electrical power system parameters.

```yaml
solar_arrays:
  num_wings: 2
  panels_per_wing: 3
  panel_area_m2: 1.2
  cell_efficiency: 0.295        # 29.5% GaAs triple-junction
  packing_factor: 0.85
  degradation_rate_per_year: 0.015
  temperature_coefficient: -0.0035  # per Kelvin
  normal_vector_body_frame: [0.0, 1.0, 0.0]

battery:
  num_strings: 2
  cells_per_string: 8
  cell_capacity_Ah: 50.0
  cell_nominal_voltage_V: 3.7
  cell_internal_resistance_ohm: 0.005
  max_dod: 0.30                 # maximum depth of discharge
  charge_efficiency: 0.97
  discharge_efficiency: 0.98
  temperature_capacity_coeff: -0.005
  eol_capacity_factor: 0.80

power_distribution:
  bus_voltage_V: 28.0
  regulated: true
  load_shed_priority_table:
    - {name: "payload_sar",            priority: 5, power_W: 300.0}
    - {name: "payload_eoir_secondary", priority: 4, power_W: 60.0}
    - {name: "payload_eoir_primary",   priority: 3, power_W: 80.0}
    - {name: "comms_xband",            priority: 2, power_W: 40.0}
    - {name: "gnc_nominal",            priority: 1, power_W: 25.0}
    - {name: "cdh_nominal",            priority: 0, power_W: 20.0}
```

Higher priority number = shed first during power deficit.

---

## config/gnc.yaml

Attitude determination, control, and reaction wheel parameters.

```yaml
attitude_determination:
  primary_sensor: "star_tracker"
  safe_hold_sensor: "sun_sensor_magnetometer"
  ekf_enabled: true
  gyro_noise_rad_s: 1.0e-5
  star_tracker_accuracy_arcsec: 3.0

attitude_control:
  law: "PID"
  kp: [0.8, 0.8, 0.6]          # proportional gains (x,y,z)
  ki: [0.02, 0.02, 0.015]       # integral gains
  kd: [5.0, 5.0, 3.5]           # derivative gains
  max_torque_Nm: [0.05, 0.05, 0.03]
  pointing_deadband_deg: 0.05

reaction_wheels:
  num_wheels: 4
  wheel_inertia_kg_m2: 0.004
  max_speed_rpm: 6000
  max_torque_Nm: 0.12
  momentum_capacity_Nms: 2.5

modes:
  - NADIR_POINT
  - SUN_POINT
  - INERTIAL_HOLD
  - TARGET_TRACK
  - SLEW
  - SAFE_HOLD
  - DETUMBLE
```

---

## config/thermal.yaml

Lumped-node thermal configuration.

```yaml
nodes:
  - id: "bus_structure"
    mass_kg: 80.0
    specific_heat_J_kgK: 900.0
    initial_temp_K: 293.0
    emissivity: 0.85
    absorptivity: 0.92
    area_m2: 4.0

heaters:
  - id: "battery_survival"
    node: "battery_pack"
    power_W: 5.0
    setpoint_K: 283.0
    deadband_K: 2.0
    mode: "survival"            # always active when battery present

limits:
  battery_pack:
    yellow_low_K: 278.0
    red_low_K: 273.0
    yellow_high_K: 318.0
    red_high_K: 323.0
```

---

## config/comms.yaml

RF link and ground station parameters.

```yaml
links:
  - id: "sband_downlink"
    band: "S"
    frequency_GHz: 2.2
    eirp_dBW: 12.0
    data_rate_bps: 1.0e6
    duty_cycle_max: 1.0
  - id: "xband_downlink"
    band: "X"
    frequency_GHz: 8.1
    eirp_dBW: 24.0
    data_rate_bps: 150.0e6
    duty_cycle_max: 1.0

ground_stations:
  - id: "GS_DENVER"
    lat_deg: 39.74
    lon_deg: -104.98
    alt_m: 1609.0
    min_elevation_deg: 5.0
```

---

## config/propulsion.yaml

Thruster and propellant tank parameters.

```yaml
propulsion_type: "monoprop_chemical"

thrusters:
  - id: "thruster_A"
    type: "monoprop"
    thrust_N: 1.0
    isp_s: 220.0
    min_pulse_ms: 20
    max_duty_cycle: 0.8
    axis_body_frame: [1.0, 0.0, 0.0]

propellant:
  propellant_mass_kg: 30.0
  tank_volume_m3: 0.035
  initial_pressure_Pa: 2.1e6
  min_operating_pressure_Pa: 0.3e6
```

---

## config/fdir.yaml

FDIR heartbeat parameters, vehicle modes, and subsystem group actions.

```yaml
heartbeat:
  timeout_s: 3.0
  max_missed: 3

vehicle_modes: [NOMINAL, DEGRADED, SAFE_MODE, EMERGENCY]

safe_mode:
  attitude_mode: "SUN_POINT"
  disable_payloads: true
  enable_beacon: true
  shed_non_essential_loads: true

subsystem_groups:
  EPS:
    apps: ["solar_array_mgr", "battery_mgr", "power_distribution", "power_budget"]
    actions:
      power_deficit: "load_shed"
      battery_critical: "safe_mode"
```

---

## config/mms.yaml

Mission Management System parameters (activity planning, resource model).

---

## config/payloads/

Each payload has its own YAML file:

| File | App | Key parameters |
|------|-----|---------------|
| `eoir_primary.yaml` | `EOIR_PRIMARY_01` | aperture_cm, focal_length_cm, detector resolution, spectral bands, integration_time_ms |
| `eoir_secondary.yaml` | `EOIR_SECONDARY_01` | Same structure as primary |
| `sar_payload.yaml` | `SAR_01` | frequency_GHz, peak_power_W, pulse_width_us, prf_Hz, swath_width_km |

---

## Inspecting Configuration at Runtime

```bash
# CLI
satsim> config show orbit
satsim> config show eps
satsim> config reload
```

```python
# Python
print(engine.config['orbit'])
print(engine.config['eps']['battery']['max_dod'])
```
