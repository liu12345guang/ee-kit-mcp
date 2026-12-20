import pytest

from ee_kit_mcp.calculators import calculate_opamp_gain


def test_inverting_amplifier_with_bandwidth():
    result = calculate_opamp_gain(
        topology="inverting",
        r1_ohm=1000.0,
        r2_ohm=10_000.0,
        input_voltage_v=0.1,
        gain_bandwidth_product_mhz=1.0,
        positive_supply_v=5.0,
        negative_supply_v=-5.0,
    )

    assert result.signal_gain_v_per_v == pytest.approx(-10.0)
    assert result.gain_db == pytest.approx(20.0)
    assert result.noise_gain_v_per_v == pytest.approx(11.0)
    assert result.closed_loop_bandwidth_hz == pytest.approx(1e6 / 11.0)
    assert result.output_voltage_v == pytest.approx(-1.0)
    assert result.warnings == []


def test_non_inverting_amplifier():
    result = calculate_opamp_gain(
        topology="non-inverting",
        r1_ohm=1000.0,
        r2_ohm=10_000.0,
        input_voltage_v=0.4,
    )

    assert result.signal_gain_v_per_v == pytest.approx(11.0)
    assert result.gain_db == pytest.approx(20.82792, abs=1e-4)
    assert result.noise_gain_v_per_v == pytest.approx(11.0)
    assert result.output_voltage_v == pytest.approx(4.4)
    assert result.closed_loop_bandwidth_hz is None


def test_rail_excursion_warning():
    result = calculate_opamp_gain(
        topology="inverting",
        r1_ohm=1000.0,
        r2_ohm=10_000.0,
        input_voltage_v=1.0,
        positive_supply_v=5.0,
        negative_supply_v=-5.0,
    )

    assert result.output_voltage_v == pytest.approx(-10.0)
    assert [warning.code for warning in result.warnings] == ["OUTPUT_EXCEEDS_RAILS"]


def test_rejects_invalid_topology_and_rails():
    with pytest.raises(ValueError, match="topology"):
        calculate_opamp_gain(topology="buffered", r1_ohm=1000.0, r2_ohm=1000.0)
    with pytest.raises(ValueError, match="positive_supply_v"):
        calculate_opamp_gain(
            topology="non-inverting",
            r1_ohm=1000.0,
            r2_ohm=1000.0,
            positive_supply_v=-5.0,
            negative_supply_v=5.0,
        )
