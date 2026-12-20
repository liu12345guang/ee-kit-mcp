import pytest

from ee_kit_mcp.calculators import calculate_led_resistor, select_e_series
from ee_kit_mcp.reference import E_SERIES_BASE


def test_standard_value_within_current_target():
    result = calculate_led_resistor(
        supply_voltage_v=5.0,
        forward_voltage_per_led_v=2.0,
        target_current_ma=20.0,
    )

    assert result.required_resistance_ohm == pytest.approx(150.0)
    assert result.selected_resistance_ohm == pytest.approx(150.0)
    assert result.series_used == "E12"
    assert result.actual_current_ma == pytest.approx(20.0)
    assert result.current_deviation_percent == pytest.approx(0.0, abs=1e-9)
    assert result.resistor_power_w == pytest.approx(0.06)
    assert result.warnings == []


def test_series_selection_reports_current_deviation():
    result = calculate_led_resistor(
        supply_voltage_v=5.0,
        forward_voltage_per_led_v=2.0,
        target_current_ma=18.0,
        resistor_series="E12",
    )

    assert result.required_resistance_ohm == pytest.approx(166.6666667)
    assert result.selected_resistance_ohm == pytest.approx(180.0)
    assert result.actual_current_ma == pytest.approx(16.6666667)
    assert result.current_deviation_percent == pytest.approx(-7.4074074, abs=1e-6)
    assert [warning.code for warning in result.warnings] == ["CURRENT_DEVIATION"]


def test_fixed_resistor_can_exceed_target_current():
    result = calculate_led_resistor(
        supply_voltage_v=5.0,
        forward_voltage_per_led_v=2.0,
        target_current_ma=20.0,
        resistor_ohm=120.0,
    )

    assert result.selected_resistance_ohm == pytest.approx(120.0)
    assert result.series_used is None
    assert result.actual_current_ma == pytest.approx(25.0)
    assert result.current_deviation_percent == pytest.approx(25.0)
    assert {warning.code for warning in result.warnings} == {
        "CURRENT_EXCEEDS_TARGET",
        "CURRENT_DEVIATION",
    }


def test_multiple_leds_in_series():
    result = calculate_led_resistor(
        supply_voltage_v=12.0,
        forward_voltage_per_led_v=2.0,
        led_count=2,
        target_current_ma=20.0,
        resistor_series="E96",
    )

    assert result.total_forward_voltage_v == pytest.approx(4.0)
    assert result.voltage_margin_v == pytest.approx(8.0)
    assert result.required_resistance_ohm == pytest.approx(400.0)
    assert result.selected_resistance_ohm == pytest.approx(402.0)
    assert result.series_used == "E96"
    assert result.actual_current_ma == pytest.approx(19.9004975)


def test_resistor_power_warning():
    result = calculate_led_resistor(
        supply_voltage_v=12.0,
        forward_voltage_per_led_v=2.0,
        target_current_ma=100.0,
    )

    assert result.selected_resistance_ohm == pytest.approx(100.0)
    assert result.resistor_power_w == pytest.approx(1.0)
    assert [warning.code for warning in result.warnings] == ["RESISTOR_POWER"]


def test_supply_must_exceed_total_forward_voltage():
    with pytest.raises(ValueError, match="must be greater than"):
        calculate_led_resistor(
            supply_voltage_v=2.0,
            forward_voltage_per_led_v=2.0,
            target_current_ma=20.0,
        )


def test_e_series_selection_and_counts():
    assert len(E_SERIES_BASE["E6"]) == 6
    assert len(E_SERIES_BASE["E12"]) == 12
    assert len(E_SERIES_BASE["E24"]) == 24
    assert len(E_SERIES_BASE["E96"]) == 96
    assert select_e_series(150.0, "E12") == pytest.approx(150.0)
    assert select_e_series(151.0, "E12") == pytest.approx(180.0)
    assert select_e_series(985.0, "E96") == pytest.approx(1000.0)
