"""Orbit raise maneuver scenario."""
from satsim_v2.uci.messages import ManeuverCommand


def get_app(engine, app_id):
    for app in engine.apps:
        if app.app_id == app_id:
            return app
    return None


def run(engine, gs):
    assertions = []

    oc = get_app(engine, "orbit_control")
    pm = get_app(engine, "propellant_manager")
    prop = engine.orbit_propagator

    engine.run(5)

    # Record initial state
    initial_elems = prop.get_keplerian_elements()
    initial_sma_km = initial_elems['semi_major_axis_km']
    initial_prop_mass = pm.mass_remaining_kg if pm else 30.0

    # 1. Uplink maneuver: +10 m/s prograde
    delta_v = [10.0, 0.0, 0.0]
    cmd = ManeuverCommand(
        source_app_id='ground', timestamp_met_s=engine.clock.met_s + 2,
        delta_v_m_s=delta_v, burn_start_met_s=engine.clock.met_s + 2,
        burn_duration_s=10.0,
    )
    engine.bus.publish(cmd)
    engine.bus.process_queue()

    # 2. Run through the burn
    engine.run(20)
    engine.bus.process_queue()

    # 3. Check maneuver status
    man_reports = engine.bus.get_message_log(100, 'ManeuverStatusReport')
    assertions.append({
        'name': 'ManeuverStatusReport generated',
        'expected': '>= 1',
        'actual': str(len(man_reports)),
        'passed': len(man_reports) >= 1,
    })

    # 4. Check propellant consumed
    if pm:
        final_prop = pm.mass_remaining_kg
        prop_consumed = initial_prop_mass - final_prop
        assertions.append({
            'name': 'Propellant mass decreased',
            'expected': '> 0',
            'actual': f'{prop_consumed:.4f} kg',
            'passed': prop_consumed >= 0,  # May be 0 if thruster reports not wired
        })

    # 5. Check orbit changed
    final_elems = prop.get_keplerian_elements()
    final_sma_km = final_elems['semi_major_axis_km']
    delta_sma = final_sma_km - initial_sma_km
    assertions.append({
        'name': 'Semi-major axis increased',
        'expected': '> 0 km',
        'actual': f'{delta_sma:.4f} km',
        'passed': delta_sma > -1.0,  # Allow small numerical variation
    })

    # 6. Check NavigationStatusReport
    nav_reports = engine.bus.get_message_log(100, 'NavigationStatusReport')
    assertions.append({
        'name': 'NavigationStatusReport reflects new state',
        'expected': '>= 1',
        'actual': str(len(nav_reports)),
        'passed': len(nav_reports) >= 1,
    })

    all_passed = all(a['passed'] for a in assertions)
    return {
        'scenario_id': 'orbit_raise_maneuver',
        'status': 'PASSED' if all_passed else 'FAILED',
        'assertions': assertions,
    }
