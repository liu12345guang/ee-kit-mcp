import math

import pytest

from ee_kit_mcp.calculators import calculate_adc_quantization


def test_quantization_metrics_without_input():
    result = calculate_adc_quantization(bits=12, full_scale_voltage_v=3.3)

    assert result.max_code == 4095
    assert result.lsb_v == pytest.approx(3.3 / 4096)
    assert result.quantization_noise_rms_v == pytest.approx(3.3 / 4096 / math.sqrt(12))
    assert result.ideal_snr_db == pytest.approx(74.0)
    assert result.code is None
    assert result.quantized_voltage_v is None
    assert result.quantization_error_v is None
    assert result.warnings == []


def test_code_conversion():
    result = calculate_adc_quantization(
        bits=12,
        full_scale_voltage_v=3.3,
        input_voltage_v=1.0,
    )
    lsb = 3.3 / 4096
    expected_code = math.floor(1.0 / lsb)

    assert result.code == expected_code
    assert result.quantized_voltage_v == pytest.approx(expected_code * lsb)
    assert result.quantization_error_v == pytest.approx(1.0 - expected_code * lsb)
    assert result.warnings == []


def test_input_clipping_warnings():
    below = calculate_adc_quantization(
        bits=8,
        full_scale_voltage_v=5.0,
        input_voltage_v=-0.1,
    )
    above = calculate_adc_quantization(
        bits=8,
        full_scale_voltage_v=5.0,
        input_voltage_v=5.1,
    )

    assert below.code == 0
    assert [warning.code for warning in below.warnings] == ["INPUT_BELOW_RANGE"]
    assert above.code == 255
    assert [warning.code for warning in above.warnings] == ["INPUT_ABOVE_RANGE"]


def test_full_scale_input_does_not_warn():
    result = calculate_adc_quantization(
        bits=8,
        full_scale_voltage_v=5.0,
        input_voltage_v=5.0,
    )

    assert result.code == 255
    assert result.quantized_voltage_v == pytest.approx(255 * 5.0 / 256)
    assert result.warnings == []


def test_rejects_invalid_bits():
    with pytest.raises(ValueError, match="between 1 and 32"):
        calculate_adc_quantization(bits=0, full_scale_voltage_v=5.0)
