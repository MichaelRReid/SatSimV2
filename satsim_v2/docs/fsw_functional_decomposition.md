# FSW Functional Decomposition

## Overview

All FSW functionality is organized into application groups. Each app inherits `BaseApp`, receives a shared config dict, software bus, clock, and OSAL reference at `initialize()` time, and implements a deterministic `tick(dt_s)` called every engine step.

## App Lifecycle

```
BaseApp.initialize(config, bus, clock, osal)
  └── _on_initialize()   # subscribe to messages, read config
BaseApp.tick(dt_s)        # called every step; O(1) required
BaseApp.emit_heartbeat()  # published every 10 ticks
BaseApp.get_telemetry()   # returns dict snapshot
BaseApp.shutdown()        # unsubscribes from bus
```

Operational states: `NOMINAL`, `DEGRADED`, `FAULT`, `SAFE_MODE`, `OFF`

---

## CDH – Command and Data Handling

| App | app_id | Responsibility |
|-----|--------|----------------|
| CommandIngestApp | `command_ingest` | Validates and routes ground commands |
| StoredCommandSequencer | `sequencer` | Manages timed command sequences; subscribes to `LoadSequenceCommand`, `AbortSequenceCommand` |
| TelemetryServer | `telemetry_server` | Aggregates telemetry from all registered sources, builds CCSDS packets |
| DataStorage | `data_storage` | Partitioned file-based payload data store |
| TimeManager | `time_manager` | MET/UTC correlation, leap-second bookkeeping |

---

## GNC – Guidance, Navigation, and Control

| App | app_id | Responsibility |
|-----|--------|----------------|
| AttitudeDetermination | `attitude_determination` | EKF sensor fusion (star tracker, sun sensor, magnetometer, gyro); publishes `AttitudeStateReport` |
| AttitudeControl | `attitude_control` | PID control law; drives 4-wheel reaction wheel assembly; subscribes to `AttitudeStateReport`, `PointingModeCommand`, `SlewCommand` |
| OrbitDetermination | `orbit_determination` | Reads propagator state; publishes `NavigationStatusReport` |
| OrbitControl | `orbit_control` | Maneuver sequencing; subscribes to `ManeuverCommand`; calls `propagator.apply_delta_v()` |
| Guidance | `guidance` | Mode arbitration, target quaternion generation for each pointing mode |

Pointing modes: `NADIR_POINT`, `SUN_POINT`, `INERTIAL_HOLD`, `TARGET_TRACK`, `SLEW`, `SAFE_HOLD`, `DETUMBLE`

---

## EPS – Electrical Power System

| App | app_id | Responsibility |
|-----|--------|----------------|
| SolarArrayManager | `solar_array_mgr` | Models 2-wing × 3-panel arrays; computes power with degradation and temperature derating; publishes `SolarArrayReport` |
| BatteryManager | `battery_mgr` | SOC integration via OCV table; DOD enforcement (max 30%); publishes `BatteryReport` |
| PowerDistribution | `power_distribution` | Bus voltage regulation (28 V); load-shed arbitration by priority table; publishes `PowerBusReport` |
| PowerBudgetManager | `power_budget` | Predicts generation vs. consumption over next orbit; publishes `PowerBudgetWarning` |

---

## Thermal

| App | app_id | Responsibility |
|-----|--------|----------------|
| ThermalModel | `thermal_model` | Lumped-node heat balance; solar/IR/albedo inputs, radiative cooling; publishes `ThermalNodeReport` |
| HeaterControl | `heater_control` | Bang-bang thermostat for each heater zone; publishes `HeaterStatusReport` |
| TemperatureMonitor | `temperature_monitor` | Checks node temperatures against yellow/red limits; publishes `ThermalLimitEvent` |

Nodes (default config): `bus_structure`, `battery_pack`, `eoir_focal_plane`

---

## Comms – Communications

| App | app_id | Responsibility |
|-----|--------|----------------|
| TransceiverControl | `transceiver` | S-band (1 Mbps) and X-band (150 Mbps) link state management; publishes `LinkStatusReport` |
| LinkProtocol | `link_protocol` | CFDP framing, acknowledgement, retransmit logic |
| Antenna | `antenna` | Antenna pointing model, elevation/azimuth tracking |
| ContactScheduler | `contact_scheduler` | Predicts contact windows with ground stations; publishes `ContactScheduleReport` |

---

## Propulsion

| App | app_id | Responsibility |
|-----|--------|----------------|
| ThrusterControl | `thruster_control` | Monoprop thruster fire sequencing; subscribes to `ThrusterFireCommand`; publishes `ThrusterReport` |
| PropellantManager | `propellant_manager` | Propellant mass bookkeeping (PVT + bookkeeping), pressure model; publishes `PropellantReport` |

Default: 2 thrusters (±X body axis), 1 N / 220 s Isp, 30 kg propellant

---

## FDIR – Fault Detection, Isolation, and Recovery

Three-level hierarchy:

| Level | App | app_id | Scope |
|-------|-----|--------|-------|
| L1 – Component | ComponentFDIR | `component_fdir` | Per-app fault codes, reset/reconfigure |
| L2 – Subsystem | SubsystemFDIR | `subsystem_fdir` | Subsystem group actions (load shed, link switch, backup activation) |
| L3 – System | SystemFDIR | `system_fdir` | Vehicle mode management; heartbeat monitoring; safe-mode transition on CRITICAL fault |
| Monitor | TelemetryLimitMonitor | `limit_monitor` | Yellow/red limit checking; rate-of-change monitoring; publishes `LimitViolationEvent` |

Vehicle modes: `NOMINAL`, `DEGRADED`, `SAFE_MODE`, `EMERGENCY`

---

## Autonomy

| App | app_id | Responsibility |
|-----|--------|----------------|
| OBCPExecutor | `obcp_executor` | Upload and execute Onboard Control Procedures (YAML step lists); publishes `OBCPStatusReport` |
| OnboardScheduler | `onboard_scheduler` | Time-tagged activity schedule; publishes `ScheduleStatusReport` |
| EventDrivenAutonomy | `event_driven` | Rule-based autonomy: event → action mapping |

---

## Payloads

| App | app_id | Responsibility |
|-----|--------|----------------|
| EOIRPayload | `EOIR_PRIMARY_01` / `EOIR_SECONDARY_01` | Electro-Optical/Infrared imager; power states (OFF→WARMUP→OPERATIONAL); collect() returns NIIRS rating, data size; publishes `ImageryReport` |
| SARPayload | `SAR_01` | Synthetic Aperture Radar; collect() returns swath width, resolution, data size; publishes `SARImageReport` |
| ATRProcessor | `atr_processor` | Automatic Target Recognition on EOIR imagery; subscribes to `ImageryReport`; publishes `TargetDetectionReport` |

---

## MMS – Mission Management System

| Module | Responsibility |
|--------|----------------|
| GroundC2Station | Uplink/downlink command routing, mission log |
| ActivityPlanner | Schedule optimization, conflict detection |
| ResourceModel | Orbit-averaged power, data volume, propellant predictions |
| FlightDynamics | Ground-side orbit determination, maneuver planning |
| DataManager | Downlinked data accounting |
