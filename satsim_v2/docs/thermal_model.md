# Thermal Model

## Overview

The thermal subsystem uses a lumped-node analysis to track spacecraft temperatures. Each thermal node represents a distinct mass (structure, battery, focal plane array, etc.) with thermal capacity, radiative properties, and external heat inputs.

Three apps cooperate:
- `ThermalModel` – integrates the heat balance ODE
- `HeaterControl` – bang-bang thermostat control
- `TemperatureMonitor` – limit checking and fault reporting

---

## Heat Balance Equation

For each node `i` at temperature T (K), per tick:

```
m·Cp·(dT/dt) = Q_solar + Q_albedo + Q_IR + Q_internal + Q_heater - Q_rad
```

| Term | Expression | Description |
|------|-----------|-------------|
| Q_solar | α · S · A · f_shadow · 0.25 | Absorbed direct solar flux |
| Q_albedo | α · S · albedo · A · f_shadow · 0.1 | Reflected Earth albedo |
| Q_IR | α · Q_Earth_IR · A · 0.25 | Earth infrared emission |
| Q_internal | user-set per node | Electrical dissipation |
| Q_heater | heater_control input | Survival/operational heater power |
| Q_rad | ε · σ · A · T⁴ | Radiative emission (Stefan-Boltzmann) |

Constants: S = 1361 W/m², albedo = 0.30, Q_Earth_IR = 237 W/m², σ = 5.670374×10⁻⁸ W/m²K⁴

The view factor (0.25) approximates a sphere receiving isotropic flux from one hemisphere.

**Shadow factor** `f_shadow`: 1.0 in sunlight, 0.0 in eclipse (set via `thermal_model.set_shadow_factor()`).

---

## Thermal Nodes (Default Configuration)

From `config/thermal.yaml`:

| Node ID | Mass (kg) | Cp (J/kgK) | Initial T (K) | ε | α | A (m²) |
|---------|-----------|-----------|---------------|---|---|--------|
| `bus_structure` | 80.0 | 900.0 | 293.0 | 0.85 | 0.92 | 4.0 |
| `battery_pack` | 12.0 | 1000.0 | 288.0 | 0.90 | 0.90 | 0.4 |
| `eoir_focal_plane` | 2.5 | 500.0 | 220.0 | 0.05 | 0.05 | 0.05 |

The EOIR focal plane uses low-emissivity MLI-like properties to maintain cryogenic temperatures.

---

## Heater Control

**App**: `HeaterControl` (`fsw/thermal/heater_control.py`)

Implements a bang-bang (hysteresis) thermostat per heater zone. Each heater has:
- A target node
- A setpoint temperature
- A deadband (±deadband_K around setpoint)
- An operational mode (`survival` or `operational`)

**Turn ON** when: T < (setpoint − deadband)
**Turn OFF** when: T > (setpoint + deadband)

Default heater configuration:

| Heater ID | Node | Power (W) | Setpoint (K) | Deadband (K) | Mode |
|-----------|------|-----------|-------------|--------------|------|
| `battery_survival` | `battery_pack` | 5.0 | 283.0 | 2.0 | survival |
| `eoir_focal_plane_operational` | `eoir_focal_plane` | 15.0 | 218.0 | 1.0 | operational |

The heater applies power by calling `thermal_model.set_heater_power(node_id, power_W)`.

**Published message**: `HeaterStatusReport` (fields: `heater_states` dict, `total_heater_power_W`)

---

## Temperature Monitor

**App**: `TemperatureMonitor` (`fsw/thermal/temperature_monitor.py`)

Checks each node against its configured yellow and red limits every tick. When a limit is violated, publishes a `ThermalLimitEvent`.

Default temperature limits from `config/thermal.yaml`:

| Node | Yellow Low (K) | Red Low (K) | Yellow High (K) | Red High (K) |
|------|---------------|------------|----------------|-------------|
| `battery_pack` | 278.0 | 273.0 | 318.0 | 323.0 |
| `eoir_focal_plane` | 215.0 | 210.0 | 230.0 | 235.0 |

Red limit violations generate `severity='ERROR'` on the FaultReport bus.

FDIR subsystem actions on thermal faults:
- `over_temperature`: `reduce_power` (payload shutdown)
- `under_temperature`: `enable_heaters`

---

## API

```python
# Read temperatures
temps = engine.apps['thermal_model'].get_all_temperatures()
# {'bus_structure': 293.1, 'battery_pack': 288.0, 'eoir_focal_plane': 220.0}

# Set internal dissipation (e.g., battery heating during discharge)
engine.apps['thermal_model'].set_internal_power('battery_pack', 5.0)  # 5 W

# Trigger eclipse thermal response
engine.apps['thermal_model'].set_shadow_factor(0.0)   # full eclipse
engine.apps['thermal_model'].set_shadow_factor(1.0)   # full sunlight
```

---

## Configuration Example

```yaml
# config/thermal.yaml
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
    mode: "survival"

limits:
  battery_pack:
    yellow_low_K: 278.0
    red_low_K: 273.0
    yellow_high_K: 318.0
    red_high_K: 323.0
```
