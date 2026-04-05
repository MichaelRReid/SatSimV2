# SatSim_V2

High-fidelity spacecraft simulation framework with a cFS-inspired layered FSW architecture.

## Features

- Deterministic tick loop with configurable step size (default 1 s, 60x acceleration)
- cFS-inspired Software Bus (pub/sub, 42 UCI message types, XML + XSD validation)
- Orbital mechanics: RK4 propagation, J2/J3, atmospheric drag, SRP, eclipse models
- Full EPS: solar arrays with degradation/temperature derating, battery SOC integration via OCV table, load shedding
- Thermal: lumped-node heat balance, heater bang-bang control, red/yellow limit monitoring
- GNC: EKF attitude determination, PID control, 4-wheel reaction assembly, 7 pointing modes
- Comms: S-band (1 Mbps) and X-band (150 Mbps) links, contact scheduling, CFDP
- Propulsion: monoprop thrusters, propellant bookkeeping, maneuver sequencing
- FDIR: 3-level hierarchy (component / subsystem / system), heartbeat monitoring, safe-mode transitions
- Autonomy: OBCP executor, onboard scheduler, event-driven rules
- Payloads: EOIR (primary + secondary), SAR, ATR
- MMS: ground station, flight dynamics, activity planner, resource model
- Interactive Rich CLI with 26 commands
- 6 simulation scenarios, 39 pytest tests

## Installation

Python 3.9+ required.

```bash
cd satsim_v2
pip install -e .
```

Dependencies: `numpy`, `scipy`, `pyyaml`, `lxml`, `jsonschema`, `rich`, `click`

## Quick Start

**Interactive CLI:**
```bash
python -m satsim_v2
# or
satsim_v2
```

**Run a scenario directly:**
```python
from satsim_v2.bus.software_bus import SoftwareBus
from cli.console import create_simulation
import importlib

SoftwareBus.reset_singleton()
engine, apps, gs = create_simulation()
mod = importlib.import_module('scenarios.nominal_ops')
result = mod.run(engine, gs)
print(result['status'])  # PASSED
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `status` | All app states and key telemetry |
| `orbit info` | ECI state, lat/lon/alt, period |
| `eps status` | Solar power, battery SOC, bus voltage, shed loads |
| `eps budget` | Predicted generation vs. consumption |
| `thermal` | Node temperatures and heater states |
| `gnc status` | Quaternion, pointing error, wheel speeds |
| `gnc slew <qw> <qx> <qy> <qz>` | Command attitude slew |
| `propulsion` | Propellant mass, thruster states |
| `comms status` | Link states, bytes downlinked |
| `payload [id]` | Payload telemetry |
| `task eoir <lat> <lon> [--mode M] [--res R] [--dur D]` | EOIR collection |
| `task sar <lat> <lon> [--dur D]` | SAR collection |
| `fdir` | Vehicle mode, active fault count |
| `service fault <app> <code>` | Inject a fault |
| `service power <app> <state>` | Send power mode command |
| `sim advance <seconds>` | Advance simulation time |
| `sim speed <factor>` | Set time acceleration |
| `sim reset` | Reset to initial conditions |
| `scenario list` | List available scenarios |
| `scenario run <name>` | Run a scenario with pass/fail report |
| `config show <subsystem>` | Inspect loaded configuration |
| `log messages [--last N] [--type T]` | Software bus message log |

## Running Tests

```bash
pytest tests/ -v
```

Test modules:

| File | Coverage |
|------|---------|
| `test_orbit_propagator.py` | RK4, force models, eclipse, state conversion |
| `test_eps_model.py` | Solar array, battery SOC, load shedding |
| `test_thermal_model.py` | Heat balance, heater control, limits |
| `test_gnc.py` | EKF propagation, PID control, reaction wheels |
| `test_software_bus.py` | Pub/sub, message queue, singleton reset |
| `test_fdir.py` | Heartbeat monitoring, safe-mode transitions |
| `test_payload.py` | EOIR/SAR collection, ATR detection |
| `test_uci_validation.py` | XML round-trip, XSD validation, all 42 types |
| `test_sequencer.py` | Stored command sequencing |
| `test_scenarios.py` | All 6 scenario end-to-end runs |

## Project Structure

```
satsim_v2/
├── satsim_v2/          # core package
│   ├── core/           # SimulationEngine, clock, OSAL, PSP
│   ├── bus/            # SoftwareBus, BaseApp, event services
│   ├── orbit/          # OrbitalPropagator, ForceModels, EclipseModel
│   ├── environment/    # solar, atmosphere, magnetic field
│   ├── fsw/            # FSW application stack
│   ├── payload/        # EOIR, SAR, ATR
│   ├── mms/            # Mission Management System
│   ├── telemetry/      # CCSDS packet, archive
│   └── uci/            # 42 message dataclasses, XML serialization
├── cli/                # interactive Rich console
├── config/             # YAML configuration files
├── scenarios/          # 6 runnable scenario scripts
├── schemas/            # uci_v6.xsd, config_schema.json
├── tests/              # 39 pytest tests
└── docs/               # documentation
```

## Architecture Overview

SatSim_V2 follows a 5-layer cFS-inspired model:

```
L5  Mission Management System (ground C2, resource model)
L4  FSW Apps (CDH, GNC, EPS, Thermal, Comms, Propulsion, FDIR, Payloads)
L3  Software Bus (pub/sub, UCI XML messages)
L2  Platform Support Package (clock, hardware abstraction)
L1  OS Abstraction Layer (timers, deterministic scheduling)
```

All inter-app communication flows through the `SoftwareBus`. Apps are isolated — no direct cross-app method calls outside of the few wired references set up in `create_simulation()`.

## Documentation

See `docs/` for detailed subsystem documentation:

- `architecture.md` — system architecture, cFS layers, module diagram
- `fsw_functional_decomposition.md` — all FSW apps, message flows
- `orbit_mechanics.md` — RK4 propagation, force models, eclipse
- `eps_model.md` — solar arrays, battery SOC, OCV table, load shedding
- `thermal_model.md` — lumped nodes, heat balance, heater control
- `gnc_model.md` — EKF, PID, reaction wheels, pointing modes
- `comms_model.md` — link budgets, contact scheduling, CFDP
- `uci_message_spec.md` — all 42 message types, XML format, XSD validation
- `scenarios_guide.md` — 6 scenarios with assertions and examples
- `configuration_guide.md` — all YAML parameters and defaults
