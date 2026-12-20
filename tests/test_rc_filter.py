import math

import pytest

from ee_kit_mcp.calculators import calculate_rc_filter


def test_cutoff_from_resistance_and_capacitance():
    result = calculate_rc_filter(
        resistance_ohm=1000.0,
        capacitance_f=1e-6,
        test_frequency_hz=159.15494309189535,
    )

    assert result.cutoff_hz == pytest.approx(159.15494309189535)
    assert result.time_constant_s == pytest.approx(0.001)
    assert result.gain_magnitude == pytest.approx(1 / math.sqrt(2), rel=1e-6)
    assert result.gain_db == pytest.approx(-3.0103, abs=1e-3)
    assert result.phase_deg == pytest.approx(-45.0, abs=1e-2)
    assert result.filter_type == "lowpass"
    assert result.warnings == []


def test_highpass_from_capacitance_and_cutoff():
    result = calculate_rc_filter(
        capacitance_f=1e-6,
        cutoff_hz=1000.0,
        filter_type="highpass",
        test_frequency_hz=1000.0,
    )

    assert result.resistance_ohm == pytest.approx(1 / (2 * math.pi * 1e-6 * 1000.0))
    assert result.capacitance_f == pytest.approx(1e-6)
    assert result.cutoff_hz == pytest.approx(1000.0)
    assert result.gain_magnitude == pytest.approx(1 / math.sqrt(2), rel=1e-6)
    assert result.phase_deg == pytest.approx(45.0, abs=1e-2)


def test_resistance_from_capacitance_and_cutoff():
    result = calculate_rc_filter(capacitance_f=1e-9, cutoff_hz=10_000.0)

    assert result.resistance_ohm == pytest.approx(1 / (2 * math.pi * 1e-9 * 10_000.0))
    assert result.test_frequency_hz is None
    assert result.gain_magnitude is None
    assert result.gain_db is None
    assert result.phase_deg is None


def test_requires_exactly_two_of_r_c_fc():
    with pytest.raises(ValueError, match="exactly two"):
        calculate_rc_filter(resistance_ohm=1000.0)
    with pytest.raises(ValueError, match="exactly two"):
        calculate_rc_filter(
            resistance_ohm=1000.0,
            capacitance_f=1e-6,
            cutoff_hz=1000.0,
        )
