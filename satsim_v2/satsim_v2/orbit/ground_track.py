"""Ground track and access window computations."""

import math
import numpy as np
from ..constants import R_EARTH_m, OMEGA_EARTH_rad_s, DEG_TO_RAD, RAD_TO_DEG


class GroundTrack:
    """Computes sub-satellite point and access windows."""

    def __init__(self):
        pass

    @staticmethod
    def sub_satellite_point(pos_eci_m: np.ndarray, t_s: float) -> tuple:
        """Return (lat_deg, lon_deg) accounting for Earth rotation."""
        theta = OMEGA_EARTH_rad_s * t_s
        cos_t = math.cos(theta)
        sin_t = math.sin(theta)

        x_eci, y_eci, z_eci = pos_eci_m[:3]
        # ECI to ECEF
        x_ecef = cos_t * x_eci + sin_t * y_eci
        y_ecef = -sin_t * x_eci + cos_t * y_eci
        z_ecef = z_eci

        lon_rad = math.atan2(y_ecef, x_ecef)
        p = math.sqrt(x_ecef**2 + y_ecef**2)
        lat_rad = math.atan2(z_ecef, p)

        return lat_rad * RAD_TO_DEG, lon_rad * RAD_TO_DEG

    @staticmethod
    def access_window(propagator, target_lat_deg: float, target_lon_deg: float,
                      alt_m: float, min_elevation_deg: float,
                      search_start_met_s: float, search_duration_s: float) -> list:
        """Return list of (start_met_s, end_met_s, max_elevation_deg) tuples."""
        windows = []
        dt = 10.0  # search step size
        in_view = False
        window_start = None
        max_elev = 0.0

        target_lat_rad = target_lat_deg * DEG_TO_RAD
        target_lon_rad = target_lon_deg * DEG_TO_RAD

        # Ground station ECEF (on surface)
        gs_ecef = np.array([
            (R_EARTH_m + alt_m) * math.cos(target_lat_rad) * math.cos(target_lon_rad),
            (R_EARTH_m + alt_m) * math.cos(target_lat_rad) * math.sin(target_lon_rad),
            (R_EARTH_m + alt_m) * math.sin(target_lat_rad)
        ])

        t = search_start_met_s
        while t < search_start_met_s + search_duration_s:
            state = propagator.state_vector()
            pos_eci = state[:3]

            # Convert satellite ECI to ECEF
            theta = OMEGA_EARTH_rad_s * t
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            x_ecef = cos_t * pos_eci[0] + sin_t * pos_eci[1]
            y_ecef = -sin_t * pos_eci[0] + cos_t * pos_eci[1]
            z_ecef = pos_eci[2]
            sat_ecef = np.array([x_ecef, y_ecef, z_ecef])

            # Vector from ground station to satellite
            diff = sat_ecef - gs_ecef
            range_m = np.linalg.norm(diff)

            # Up vector at ground station
            up = gs_ecef / np.linalg.norm(gs_ecef)
            sin_elev = np.dot(diff, up) / range_m
            elev_deg = math.asin(np.clip(sin_elev, -1, 1)) * RAD_TO_DEG

            if elev_deg >= min_elevation_deg:
                if not in_view:
                    window_start = t
                    max_elev = elev_deg
                    in_view = True
                else:
                    max_elev = max(max_elev, elev_deg)
            else:
                if in_view:
                    windows.append((window_start, t, max_elev))
                    in_view = False

            t += dt

        if in_view:
            windows.append((window_start, t, max_elev))

        return windows

    @staticmethod
    def elevation_angle_deg(sat_ecef: np.ndarray, gs_ecef: np.ndarray) -> float:
        """Compute elevation angle from ground station to satellite."""
        diff = sat_ecef - gs_ecef
        up = gs_ecef / np.linalg.norm(gs_ecef)
        sin_elev = np.dot(diff, up) / np.linalg.norm(diff)
        return math.asin(np.clip(sin_elev, -1, 1)) * RAD_TO_DEG

    @staticmethod
    def coverage_grid(propagator, resolution_deg: float, duration_s: float) -> np.ndarray:
        """Return 2D array of revisit times over lat/lon grid."""
        nlat = int(180 / resolution_deg)
        nlon = int(360 / resolution_deg)
        grid = np.full((nlat, nlon), np.inf)
        last_visit = np.full((nlat, nlon), -np.inf)

        dt = 10.0
        t = 0.0
        while t < duration_s:
            state = propagator.state_vector()
            lat, lon = GroundTrack.sub_satellite_point(state[:3], t)
            ilat = int((lat + 90) / resolution_deg) % nlat
            ilon = int((lon + 180) / resolution_deg) % nlon

            if last_visit[ilat, ilon] > -np.inf:
                revisit = t - last_visit[ilat, ilon]
                grid[ilat, ilon] = min(grid[ilat, ilon], revisit)
            last_visit[ilat, ilon] = t

            propagator.propagate(dt)
            t += dt

        return grid
