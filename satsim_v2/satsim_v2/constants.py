"""
Central registry of all physical constants used throughout SatSim_V2.
No other module may define numeric physical constants inline.
All units are SI unless otherwise noted in the variable name.
"""

# Gravitational constant [m^3 kg^-1 s^-2]
G_m3_kg_s2 = 6.67430e-11

# Earth gravitational parameter [m^3 s^-2]
MU_EARTH_m3_s2 = 3.986004418e14

# Earth mean radius [m]
R_EARTH_m = 6.371e6

# Earth J2 zonal harmonic coefficient [-]
J2 = 1.08263e-3

# Earth J3 zonal harmonic coefficient [-]
J3 = -2.5327e-6

# Earth rotation rate [rad s^-1]
OMEGA_EARTH_rad_s = 7.2921150e-5

# Solar irradiance at 1 AU [W m^-2]
SOLAR_CONSTANT_W_m2 = 1361.0

# Astronomical unit [m]
AU_m = 1.495978707e11

# Stefan-Boltzmann constant [W m^-2 K^-4]
STEFAN_BOLTZMANN_W_m2_K4 = 5.670374419e-8

# Boltzmann constant [J K^-1]
BOLTZMANN_J_K = 1.380649e-23

# Speed of light in vacuum [m s^-1]
C_LIGHT_m_s = 2.99792458e8

# Zero degrees Celsius in Kelvin [K]
T_ZERO_K = 273.15

# Standard gravitational acceleration [m s^-2]
G0_m_s2 = 9.80665

# Earth equatorial radius [m]
R_EARTH_EQUATORIAL_m = 6.3781e6

# Earth polar radius [m]
R_EARTH_POLAR_m = 6.3568e6

# Earth flattening factor [-]
EARTH_FLATTENING = 1.0 / 298.257223563

# Sun radius [m]
R_SUN_m = 6.957e8

# Earth albedo factor [-]
EARTH_ALBEDO = 0.3

# Earth infrared emission [W m^-2]
EARTH_IR_W_m2 = 237.0

# Pi
import math
PI = math.pi
TWO_PI = 2.0 * math.pi
DEG_TO_RAD = math.pi / 180.0
RAD_TO_DEG = 180.0 / math.pi
