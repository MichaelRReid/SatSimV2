# EPS Model

## Architecture

The Electrical Power System comprises four FSW apps that communicate via the software bus:

```
SolarArrayManager  ──┐
                      ├─▶ PowerDistribution ──▶ PowerBudgetManager
BatteryManager     ──┘
```

Each app publishes a report every tick and the power distribution app calls `battery_mgr.update_power()` directly to integrate SOC.

---

## Solar Arrays

**App**: `SolarArrayManager` (`fsw/eps/solar_array.py`)

**Power model** (per tick):

```
P_wing = S · A_panel · N_panels · η_cell · f_pack · f_deg · f_temp · f_MPPT
P_total = P_wing × N_wings
```

Where:
- S = 1361 W/m² (solar constant)
- f_temp = max(0, 1 + α_T × (T_panel − 298.15 K))  (α_T = −0.0035/K)
- f_deg = (1 − d_year)^years  (d_year = 0.015/year)
- f_MPPT = 0.97 (MPPT efficiency factor)

During eclipse, `total_power_W = 0`.

**Configuration** (`config/eps.yaml`):

| Parameter | Default | Description |
|-----------|---------|-------------|
| `num_wings` | 2 | Number of solar array wings |
| `panels_per_wing` | 3 | Panels per wing |
| `panel_area_m2` | 1.2 | Area per panel (m²) |
| `cell_efficiency` | 0.295 | 29.5% triple-junction GaAs |
| `packing_factor` | 0.85 | Cell packing density |
| `degradation_rate_per_year` | 0.015 | 1.5%/year EOL degradation |
| `temperature_coefficient` | −0.0035 | Power/K |
| `normal_vector_body_frame` | [0, 1, 0] | Panel normal in body frame |

**Published message**: `SolarArrayReport` (fields: `power_W_per_wing`, `total_power_W`, `efficiency`, `degradation_factor`, `eclipse_state`)

---

## Battery

**App**: `BatteryManager` (`fsw/eps/battery.py`)

**Pack topology**: N_strings × N_cells_per_string Li-ion cells in series.

Default: 2 strings × 8 cells = 100 Ah total capacity (16-cell string voltage ≈ 59.2 V nominal).

### SOC Integration

```
ΔAh = I_eff × (dt / 3600)
SOC_new = SOC + ΔAh / C_total
```

Charging: `I_eff = I × η_charge` (η = 0.97)
Discharging: `I_eff = I / η_discharge` (η = 0.98)

SOC is clipped to [0, 1].

### OCV Table (5-point lookup)

| SOC | Cell Voltage (V) |
|-----|-----------------|
| 0.00 | 3.0 |
| 0.25 | 3.4 |
| 0.50 | 3.6 |
| 0.75 | 3.8 |
| 1.00 | 4.15 |

Pack terminal voltage = OCV(SOC) × N_cells_per_string − I × R_int × N_cells_per_string

### DOD Enforcement

When `SOC ≤ (1 − max_dod)`, a `FaultReport` with code `DOD_LIMIT` and severity `WARNING` is published. Default max_dod = 0.30 (30% depth of discharge).

**Configuration** (`config/eps.yaml`):

| Parameter | Default |
|-----------|---------|
| `num_strings` | 2 |
| `cells_per_string` | 8 |
| `cell_capacity_Ah` | 50.0 |
| `cell_nominal_voltage_V` | 3.7 |
| `cell_internal_resistance_ohm` | 0.005 |
| `max_dod` | 0.30 |
| `charge_efficiency` | 0.97 |
| `discharge_efficiency` | 0.98 |
| `eol_capacity_factor` | 0.80 |

**Published message**: `BatteryReport` (fields: `soc`, `voltage_V`, `current_A`, `temperature_K`, `capacity_remaining_Ah`, `state`)

---

## Power Distribution

**App**: `PowerDistribution` (`fsw/eps/power_distribution.py`)

**Bus voltage**: 28 V regulated.

**Load shedding**: When generation cannot meet load, loads are shed in reverse priority order (highest priority number = shed first):

| Load | Priority | Power (W) |
|------|----------|-----------|
| `payload_sar` | 5 | 300.0 |
| `payload_eoir_secondary` | 4 | 60.0 |
| `payload_eoir_primary` | 3 | 80.0 |
| `comms_xband` | 2 | 40.0 |
| `gnc_nominal` | 1 | 25.0 |
| `cdh_nominal` | 0 | 20.0 |

Shed loads are listed in `PowerBusReport.shed_loads`.

**Published message**: `PowerBusReport` (fields: `bus_voltage_V`, `total_load_W`, `generation_W`, `net_balance_W`, `shed_loads`)

---

## Power Budget Manager

**App**: `PowerBudgetManager` (`fsw/eps/power_budget.py`)

Predicts energy balance over the next orbit period. Publishes `PowerBudgetWarning` when the predicted energy margin falls below threshold.

---

## Eclipse Integration

The `SolarArrayManager.set_eclipse_state(True)` method zeroes all array power. This is called by the orbital eclipse model when the spacecraft enters shadow. The battery automatically transitions to `DISCHARGING` state during eclipse periods.

```python
# Programmatic eclipse injection (used in scenarios)
solar_array = engine.apps['solar_array_mgr']
solar_array.set_eclipse_state(True)   # enter eclipse
solar_array.set_eclipse_state(False)  # exit eclipse
```
