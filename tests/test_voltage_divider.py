import pytest

from ee_kit_mcp.calculators import calculate_voltage_divider


def test_unloaded_divider_with_tolerance():
    result = calculate_voltage_divider(
        input_voltage_v=12.0,
        resistor_top_ohm=10_000.0,
        resistor_bottom_ohm=10_000.0,
        tolerance_percent=1.0,
    )

    assert result.output_voltage_v == pytest.approx(6.0)
    assert result.output_voltage_min_v == pytest.approx(5.94)
    assert result.output_voltage_max_v == pytest.approx(6.06)
    assert result.divider_current_ma == pytest.approx(0.6)
    assert result.effective_bottom_resistance_ohm == pytest.approx(10_000.0)
    assert result.top_resistor_power_w == pytest.approx(0.0036)
    assert result.bottom_resistor_power_w == pytest.approx(0.0036)
    assert result.load_current_ma is None
    assert result.load_power_w is None
    assert result.loaded is False
    assert result.warnings == []


def test_loaded_divider_and_load_effect_warning():
    result = calculate_voltage_divider(
        input_voltage_v=12.0,
        resistor_top_ohm=10_000.0,
        resistor_bottom_ohm=10_000.0,
        load_resistance_ohm=10_000.0,
    )

    assert result.loaded is True
    assert result.output_voltage_v == pytest.approx(4.0)
    assert result.effective_bottom_resistance_ohm == pytest.approx(5_000.0)
    assert result.divider_current_ma == pytest.approx(0.8)
    assert result.load_current_ma == pytest.approx(0.4)
    assert result.load_power_w == pytest.approx(0.0016)
    assert result.top_resistor_power_w == pytest.approx(0.0064)
    assert result.bottom_resistor_power_w == pytest.approx(0.0016)
    assert [warning.code for warning in result.warnings] == ["LOAD_EFFECT"]


def test_rejects_invalid_inputs():
    with pytest.raises(ValueError, match="greater than zero"):
        calculate_voltage_divider(
            input_voltage_v=5.0,
            resistor_top_ohm=0.0,
            resistor_bottom_ohm=1000.0,
        )
    with pytest.raises(ValueError, match="between 0 and 100"):
        calculate_voltage_divider(
            input_voltage_v=5.0,
            resistor_top_ohm=1000.0,
            resistor_bottom_ohm=1000.0,
            tolerance_percent=101.0,
        )
