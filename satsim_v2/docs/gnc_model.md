# GNC Model

## Architecture

The GNC subsystem consists of five FSW apps:

```
OrbitDetermination  ──▶ NavigationStatusReport
AttitudeDetermination ─▶ AttitudeStateReport
                               │
                               ▼
                        AttitudeControl ──▶ reaction wheel torques
                               ▲
                        Guidance ─────────▶ target quaternion
OrbitControl ──▶ ManeuverCommand handling, delta-V application
```

---

## Attitude Determination (EKF)

**App**: `AttitudeDetermination` (`fsw/gnc/attitude_determination.py`)

**State vector**: `[q0, q1, q2, q3, ωx, ωy, ωz, bx, by, bz]`
(quaternion + body angular rate + gyro bias, 10-element)

**EKF covariance**: initialized as 0.01·I₁₀.

### Quaternion Propagation

Each tick, the attitude quaternion is integrated from the current angular rate estimate (rate minus bias):

```
ω_corrected = ω_meas − b_gyro
half_angle = 0.5 · |ω_corrected| · dt
axis = ω_corrected / |ω_corrected|
dq = [cos(half_angle), axis·sin(half_angle)]
q_new = q ⊗ dq,  then normalize
```

### Sensor Modes

| Condition | AD Mode | Sensors Used |
|-----------|---------|-------------|
| Sunlit | `fine_pointing` | Star tracker (primary), gyros |
| Eclipse | `safe_hold` | Sun sensor + magnetometer |
| Deep fault | `acquisition` | Gyros only |

Star tracker accuracy: 3 arcsec (1σ). Gyro noise: 1×10⁻⁵ rad/s.

**Published message**: `AttitudeStateReport` (fields: `quaternion`, `angular_rate_rad_s`, `pointing_error_deg`, `mode`, `sensor_status`)

---

## Attitude Control (PID)

**App**: `AttitudeControl` (`fsw/gnc/attitude_control.py`)

**Control law**: quaternion-error PID with reaction wheel allocation.

### Error Computation

```
q_err = q_current⁻¹ ⊗ q_target
error_angle ≈ 2 · q_err[1:4]   (small-angle approximation)
```

### PID Law

```
τ = −(Kp·e + Ki·∫e dt + Kd·ė)
τ = clip(τ, −τ_max, +τ_max)
```

Default gains (from `config/gnc.yaml`):

| Axis | Kp | Ki | Kd | τ_max (Nm) |
|------|----|----|-----|-----------|
| X | 0.8 | 0.02 | 5.0 | 0.05 |
| Y | 0.8 | 0.02 | 5.0 | 0.05 |
| Z | 0.6 | 0.015 | 3.5 | 0.03 |

Integral windup limit: ±0.5 rad.

### Reaction Wheel Dynamics

Four-wheel assembly (pyramid configuration). Wheel speed update per tick:

```
ΔΩ = (τ / I_wheel) · dt · (60 / 2π)  [RPM]
Ω_new = clip(Ω + ΔΩ, −6000, +6000 RPM)
```

Wheel inertia: 0.004 kg·m², max torque: 0.12 Nm, momentum capacity: 2.5 Nms.

**Published message**: wheel speeds and torque commands in `get_telemetry()` dict.

---

## Pointing Modes

Managed by `Guidance` app; commanded via `PointingModeCommand` message.

| Mode | Description | Target Quaternion Source |
|------|-------------|--------------------------|
| `NADIR_POINT` | Payload nadir | Derived from position vector |
| `SUN_POINT` | Solar power generation | Derived from sun vector |
| `INERTIAL_HOLD` | Fixed inertial attitude | User-specified |
| `TARGET_TRACK` | Ground target | Target lat/lon → quaternion |
| `SLEW` | Commanded slew | `SlewCommand.target_quaternion` |
| `SAFE_HOLD` | Sun-pointing fallback | Sun sensor |
| `DETUMBLE` | Rate damping | B-dot or Bdot-magnetorquer |

Pointing deadband: 0.05° — no control torque commanded within deadband.

---

## Orbit Determination

**App**: `OrbitDetermination` (`fsw/gnc/orbit_determination.py`)

Reads the ECI state vector directly from `OrbitalPropagator` each tick and publishes:

**Published message**: `NavigationStatusReport` (fields: `position_eci_m`, `velocity_eci_m_s`, `lat_deg`, `lon_deg`, `alt_m`, `eclipse_status`, `next_contact_met_s`, `next_eclipse_entry_met_s`, `next_eclipse_exit_met_s`)

---

## Orbit Control

**App**: `OrbitControl` (`fsw/gnc/orbit_control.py`)

Subscribes to `ManeuverCommand`. At `burn_start_met_s`, calls `propagator.apply_delta_v(delta_v_m_s)`.

Publishes `ManeuverStatusReport` with achieved delta-V and propellant consumed.

---

## CLI Commands

```
gnc status                          # quaternion, pointing error, wheel speeds, mode
gnc slew <qw> <qx> <qy> <qz>       # command slew to target quaternion
```

---

## Configuration Example

```yaml
# config/gnc.yaml
attitude_determination:
  primary_sensor: "star_tracker"
  safe_hold_sensor: "sun_sensor_magnetometer"
  ekf_enabled: true
  gyro_noise_rad_s: 1.0e-5
  star_tracker_accuracy_arcsec: 3.0

attitude_control:
  law: "PID"
  kp: [0.8, 0.8, 0.6]
  ki: [0.02, 0.02, 0.015]
  kd: [5.0, 5.0, 3.5]
  max_torque_Nm: [0.05, 0.05, 0.03]
  pointing_deadband_deg: 0.05

reaction_wheels:
  num_wheels: 4
  wheel_inertia_kg_m2: 0.004
  max_speed_rpm: 6000
  max_torque_Nm: 0.12
  momentum_capacity_Nms: 2.5
```
