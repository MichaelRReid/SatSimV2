# SatSim_V2 System Architecture

## Overview

SatSim_V2 is a high-fidelity spacecraft simulation framework modeled on NASA's Core Flight System (cFS) layered architecture. It provides a deterministic tick loop, a pub/sub software bus, and a full FSW application stack covering orbital mechanics, EPS, thermal, GNC, comms, propulsion, FDIR, autonomy, and payloads.

## cFS-Inspired Layer Model

```
┌───────────────────────────────────────────────┐
│  L5 – Mission Management System (MMS)          │
│     Ground C2, Activity Planner, Resource Model│
├───────────────────────────────────────────────┤
│  L4 – FSW Applications                         │
│     CDH, GNC, EPS, Thermal, Comms, Prop, FDIR  │
│     Autonomy, Payloads                          │
├───────────────────────────────────────────────┤
│  L3 – Software Bus (SB)                         │
│     Pub/Sub messaging, event services,          │
│     table manager                               │
├───────────────────────────────────────────────┤
│  L2 – Platform Support Package (PSP)            │
│     Clock, time services, hardware abstraction  │
├───────────────────────────────────────────────┤
│  L1 – OS Abstraction Layer (OSAL)               │
│     Timers, callbacks, deterministic scheduling │
└───────────────────────────────────────────────┘
```

## Module Diagram

```
SimulationEngine
├── SimulationClock (MET tracking, callbacks)
├── SimOSAL (timer abstractions)
├── SimPSP (platform services)
├── SoftwareBus (singleton pub/sub)
├── OrbitalPropagator (RK4 + force models)
├── EnvironmentModels (solar, atmosphere, magnetic)
└── FSW Apps (registered via register_app())
    ├── CDH: command_ingest, sequencer, telemetry_server,
    │        data_storage, time_manager
    ├── GNC: attitude_determination, attitude_control,
    │        orbit_determination, orbit_control, guidance
    ├── EPS: solar_array_mgr, battery_mgr,
    │        power_distribution, power_budget
    ├── Thermal: thermal_model, heater_control,
    │            temperature_monitor
    ├── Comms: transceiver, link_protocol, antenna,
    │          contact_scheduler
    ├── Propulsion: thruster_control, propellant_manager
    ├── FDIR: system_fdir (L3), subsystem_fdir (L2),
    │         component_fdir (L1), limit_monitor
    ├── Autonomy: obcp_executor, onboard_scheduler,
    │             event_driven
    └── Payloads: eoir_primary, eoir_secondary, sar, atr_processor
```

## Tick Loop

Each call to `engine.tick(dt_s)` executes in strict order:

1. Propagate orbit (RK4 step)
2. Update environment models (solar position)
3. Advance simulation clock, fire due callbacks
4. Process software bus message queue
5. Call `tick(dt_s)` on every registered FSW app

The default step size is 1.0 s (configurable in `config/orbit.yaml`). Time acceleration defaults to 60x.

## Key Design Principles

- **Determinism**: fixed-step integration, no threading, reproducible runs
- **Isolation**: all inter-app communication via the software bus; no direct cross-app calls
- **Configuration-driven**: all subsystem parameters live in YAML files under `config/`
- **cFS-inspired BaseApp**: every FSW app inherits `BaseApp`, which enforces `initialize()`, `tick()`, `emit_heartbeat()`, `get_telemetry()`, and `shutdown()` lifecycle
- **UCI messaging**: all bus messages are typed Python dataclasses that round-trip through XML validated against `schemas/uci_v6.xsd`

## Directory Layout

```
satsim_v2/
├── satsim_v2/          # core package
│   ├── core/           # engine, clock, OSAL, PSP
│   ├── bus/            # software bus, base app, event services
│   ├── orbit/          # propagator, force models, eclipse, ground track
│   ├── environment/    # solar, atmosphere, magnetic field, space weather
│   ├── fsw/            # FSW application stack
│   │   ├── cdh/        ├── gnc/  ├── eps/  ├── thermal/
│   │   ├── comms/      ├── propulsion/  ├── fdir/
│   │   ├── autonomy/   └── mechanisms/ maintenance/
│   ├── payload/        # EOIR, SAR, ATR
│   ├── mms/            # ground station, flight dynamics, resource model
│   ├── telemetry/      # CCSDS packet, archive
│   └── uci/            # message dataclasses, XML serialization, XSD loader
├── cli/                # interactive Rich console
├── config/             # YAML configuration files
├── scenarios/          # 6 runnable scenario scripts
├── schemas/            # uci_v6.xsd, config_schema.json
├── tests/              # 39 pytest tests
└── docs/               # this documentation
```
