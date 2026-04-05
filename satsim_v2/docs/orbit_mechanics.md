# Orbital Mechanics

## Keplerian Elements

The propagator initializes from six classical orbital elements:

| Parameter | Config key | Default | Description |
|-----------|-----------|---------|-------------|
| Semi-major axis | `semi_major_axis_km` | 6928.0 km | ~550 km altitude LEO |
| Eccentricity | `eccentricity` | 0.0001 | Near-circular |
| Inclination | `inclination_deg` | 45.0° | |
| RAAN | `raan_deg` | 0.0° | Right ascension of ascending node |
| Arg of perigee | `arg_of_perigee_deg` | 0.0° | |
| True anomaly | `true_anomaly_deg` | 0.0° | Initial position in orbit |

At initialization these are converted to an ECI Cartesian state vector `[x, y, z, vx, vy, vz]` via the standard perifocal frame rotation.

## RK4 Propagation

The propagator integrates the equations of motion using the classical 4th-order Runge-Kutta method:

```
k1 = f(y_n, t_n)
k2 = f(y_n + 0.5·dt·k1, t_n + 0.5·dt)
k3 = f(y_n + 0.5·dt·k2, t_n + 0.5·dt)
k4 = f(y_n + dt·k3, t_n + dt)
y_{n+1} = y_n + (dt/6)·(k1 + 2k2 + 2k3 + k4)
```

Default step size: **1.0 s** (configurable via `propagator.step_size_s`).

## Force Models

Configured in `config/orbit.yaml` under `propagator.force_models`:

### Two-Body Gravity (always active)

```
a_2body = -μ/r³ · r_vec
```

Constants: μ = 3.986004418×10¹⁴ m³/s², R_Earth = 6.371×10⁶ m

### J2 Perturbation (`j2: true`)

Oblateness-induced acceleration in ECI:

```
coeff = 1.5 · J2 · μ · R_Earth² / r⁵
ax = coeff · x · (5(z/r)² - 1)
ay = coeff · y · (5(z/r)² - 1)
az = coeff · z · (5(z/r)² - 3)
```

J2 = 1.08263×10⁻³. Causes nodal precession of ~7°/day at 550 km.

### J3 Perturbation (`j3: false` by default)

Third zonal harmonic (J3 = −2.5327×10⁻⁶). Models pear-shaped Earth asymmetry. Enabled for high-precision long-duration propagations.

### Atmospheric Drag (`atmospheric_drag: true`)

```
a_drag = -0.5 · ρ · Cd · (A/m) · |v_rel| · v_rel
```

Where `v_rel` is velocity relative to co-rotating atmosphere. Density ρ is computed from a 17-point exponential lookup table (NRLMSISE-00 simplified) covering 0–2000 km altitude.

Vehicle parameters from `config/vehicle.yaml`:

| Parameter | Default |
|-----------|---------|
| Drag coefficient Cd | 2.2 |
| Cross-section area | 2.5 m² |
| Mass | 450 kg |

### Solar Radiation Pressure (`solar_radiation_pressure: true`)

```
a_srp = -P · (1 + Cr) · (A/m) · sun_dir
P = S / c  (radiation pressure at 1 AU, ~4.56×10⁻⁶ N/m²)
```

Solar reflectivity Cr = 0.3 (default). Eclipse check suppresses SRP in shadow.

## Eclipse Models

Two shadow models available in `EclipseModel`:

**Cylindrical** (default): spacecraft is in shadow if it is on the anti-sun side and its perpendicular distance from the Earth-Sun line is less than R_Earth.

**Conical**: computes apparent angular radii of Sun (θ_sun) and Earth (θ_earth) from spacecraft. Returns:
- 0.0 (full umbra): angle < θ_earth − θ_sun
- 1.0 (full sunlight): angle > θ_earth + θ_sun
- Linear interpolation in penumbra region

`EclipseModel.next_eclipse_entry()` searches forward in time (10 s steps, up to 7200 s) to find the next entry/exit pair.

## Coordinate Frames

| Frame | Usage |
|-------|-------|
| ECI (Earth-Centered Inertial) | Integration frame for propagator |
| ECEF | Computed for ground-track via Earth rotation: θ = ω_Earth × t |
| Geodetic | Lat/lon/alt via spherical approximation |

```python
# Access current state
elems = engine.orbit_propagator.get_keplerian_elements()
lat, lon, alt = engine.orbit_propagator.get_lat_lon_alt()
state = engine.orbit_propagator.state_vector()  # [x,y,z,vx,vy,vz] in ECI (m, m/s)
```

## Maneuvers

Instantaneous delta-V applied to the velocity vector:

```python
engine.orbit_propagator.apply_delta_v(np.array([10.0, 0.0, 0.0]))  # +10 m/s prograde
```

For commanded maneuvers, publish a `ManeuverCommand` message; `OrbitControl` subscribes and calls `apply_delta_v()` at the specified `burn_start_met_s`.

## Orbital Period

Computed from Kepler's third law using current osculating semi-major axis:

```
T = 2π · √(a³/μ)
```

At 550 km altitude: T ≈ 5765 s (≈96 min).

## Configuration Example

```yaml
# config/orbit.yaml
orbit:
  semi_major_axis_km: 6928.0
  eccentricity: 0.0001
  inclination_deg: 45.0
  raan_deg: 0.0
  arg_of_perigee_deg: 0.0
  true_anomaly_deg: 0.0

propagator:
  method: "RK4"
  step_size_s: 1.0
  force_models:
    j2: true
    j3: false
    atmospheric_drag: true
    solar_radiation_pressure: true
```
