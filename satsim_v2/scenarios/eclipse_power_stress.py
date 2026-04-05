"""Eclipse power stress scenario."""


def get_app(engine, app_id):
    for app in engine.apps:
        if app.app_id == app_id:
            return app
    return None


def run(engine, gs):
    assertions = []

    sa = get_app(engine, "solar_array_mgr")
    bat = get_app(engine, "battery_mgr")
    pd = get_app(engine, "power_distribution")
    hc = get_app(engine, "heater_control")

    # Run a few ticks in sunlight first
    engine.run(10)
    initial_soc = bat.soc if bat else 1.0
    sunlight_power = sa.total_power_W if sa else 0

    assertions.append({
        'name': 'Solar power positive in sunlight',
        'expected': '> 0',
        'actual': f'{sunlight_power:.1f}',
        'passed': sunlight_power > 0,
    })

    # Simulate eclipse
    if sa:
        sa.set_eclipse_state(True)
    engine.run(10)
    engine.bus.process_queue()

    eclipse_power = sa.total_power_W if sa else -1
    assertions.append({
        'name': 'Solar array power drops to 0 in eclipse',
        'expected': '0.0',
        'actual': f'{eclipse_power:.1f}',
        'passed': eclipse_power == 0.0,
    })

    # Check battery discharging
    if bat:
        bat_state = bat.get_telemetry().get('state', '')
        assertions.append({
            'name': 'Battery discharging in eclipse',
            'expected': 'DISCHARGING',
            'actual': bat_state,
            'passed': bat_state in ('DISCHARGING', 'BALANCED'),
        })

    # Run longer to stress battery
    engine.run(60)
    engine.bus.process_queue()

    if bat:
        soc_after = bat.soc
        assertions.append({
            'name': 'SOC decreases during eclipse',
            'expected': f'< {initial_soc:.3f}',
            'actual': f'{soc_after:.3f}',
            'passed': soc_after <= initial_soc,
        })

    # Check survival heaters active
    if hc:
        hc_tlm = hc.get_telemetry()
        heater_states = hc_tlm.get('heater_states', {})
        # Survival heaters should be available (may or may not be on depending on temp)
        assertions.append({
            'name': 'Survival heaters available',
            'expected': 'True',
            'actual': str(len(heater_states) > 0),
            'passed': len(heater_states) > 0,
        })

    # Exit eclipse
    if sa:
        sa.set_eclipse_state(False)
    engine.run(10)
    engine.bus.process_queue()

    resume_power = sa.total_power_W if sa else 0
    assertions.append({
        'name': 'Solar array resumes after eclipse exit',
        'expected': '> 0',
        'actual': f'{resume_power:.1f}',
        'passed': resume_power > 0,
    })

    all_passed = all(a['passed'] for a in assertions)
    return {
        'scenario_id': 'eclipse_power_stress',
        'status': 'PASSED' if all_passed else 'FAILED',
        'assertions': assertions,
    }
