import math

import pytest

from ee_kit_mcp.calculators import calculate_thermal_noise

K_BOLTZMANN = 1.380649e-23


def test_thermal_noise_with_bandwidth():
    result = calculate_thermal_noise(
        resistance_ohm=1000.0,
        temperature_k=300.0,
        bandwidth_hz=10_000.0,
    )
    expected_density = math.sqrt(4 * K_BOLTZMANN * 300.0 * 1000.0)

    assert result.noise_voltage_density_v_per_sqrt_hz == pytest.approx(expected_density)
    assert result.noise_voltage_density_nv_per_sqrt_hz == pytest.approx(expected_density * 1e9)
    assert result.rms_noise_voltage_v == pytest.approx(expected_density * math.sqrt(10_000.0))
    assert result.available_noise_power_w == pytest.approx(K_BOLTZMANN * 300.0 * 10_000.0)
    assert result.warnings == []


def test_thermal_noise_density_only():
    result = calculate_thermal_noise(resistance_ohm=50.0, temperature_k=290.0)

    assert result.rms_noise_voltage_v is None
    assert result.available_noise_power_w is None
    assert result.noise_voltage_density_v_per_sqrt_hz > 0


def test_rejects_absolute_zero():
    with pytest.raises(ValueError, match="greater than zero"):
        calculate_thermal_noise(resistance_ohm=1000.0, temperature_k=0.0)
