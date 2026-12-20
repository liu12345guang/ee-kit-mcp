"""Structured results returned by EE-Kit calculators."""

from typing import Literal

from pydantic import BaseModel, Field


class ToolWarning(BaseModel):
    """A deterministic design caveat raised by a calculator."""

    code: str = Field(description="Stable machine-readable warning code.")
    message: str = Field(description="Human-readable explanation of the caveat.")


class CalculationResult(BaseModel):
    """Fields shared by every calculator result."""

    formula: list[str] = Field(
        description="Equations used, including substituted forms where useful."
    )
    assumptions: list[str] = Field(description="Model assumptions and idealizations.")
    warnings: list[ToolWarning] = Field(
        default_factory=list,
        description="Design caveats that should be surfaced together with the numbers.",
    )


class VoltageDividerResult(CalculationResult):
    """Loaded two-resistor voltage divider with resistor tolerance extremes."""

    input_voltage_v: float
    top_resistance_ohm: float
    bottom_resistance_ohm: float
    load_resistance_ohm: float | None
    tolerance_percent: float
    loaded: bool
    effective_bottom_resistance_ohm: float
    output_voltage_v: float
    output_voltage_min_v: float
    output_voltage_max_v: float
    divider_current_ma: float
    load_current_ma: float | None
    load_power_w: float | None
    top_resistor_power_w: float
    bottom_resistor_power_w: float


class RcFilterResult(CalculationResult):
    """First-order RC filter parameters and optional small-signal response."""

    resistance_ohm: float
    capacitance_f: float
    cutoff_hz: float
    time_constant_s: float
    filter_type: Literal["lowpass", "highpass"]
    test_frequency_hz: float | None
    gain_magnitude: float | None
    gain_db: float | None
    phase_deg: float | None


class OpAmpGainResult(CalculationResult):
    """Ideal op-amp gain, noise gain, optional bandwidth, and rail check."""

    topology: Literal["inverting", "non-inverting"]
    r1_ohm: float
    r2_ohm: float
    input_voltage_v: float | None
    signal_gain_v_per_v: float
    gain_db: float
    noise_gain_v_per_v: float
    gain_bandwidth_product_mhz: float | None
    closed_loop_bandwidth_hz: float | None
    output_voltage_v: float | None
    positive_supply_v: float | None
    negative_supply_v: float | None


class LedResistorResult(CalculationResult):
    """Series LED current-limiting resistor calculation."""

    supply_voltage_v: float
    forward_voltage_per_led_v: float
    led_count: int
    target_current_ma: float
    total_forward_voltage_v: float
    voltage_margin_v: float
    required_resistance_ohm: float
    selected_resistance_ohm: float
    series_used: Literal["E6", "E12", "E24", "E96"] | None
    actual_current_ma: float
    current_deviation_percent: float
    resistor_power_w: float


class AdcQuantizationResult(CalculationResult):
    """Ideal unipolar ADC quantization metrics and optional code conversion."""

    bits: int
    full_scale_voltage_v: float
    max_code: int
    lsb_v: float
    quantization_noise_rms_v: float
    ideal_snr_db: float
    input_voltage_v: float | None
    code: int | None
    quantized_voltage_v: float | None
    quantization_error_v: float | None


class ThermalNoiseResult(CalculationResult):
    """Johnson-Nyquist thermal noise of a resistor."""

    resistance_ohm: float
    temperature_k: float
    noise_voltage_density_v_per_sqrt_hz: float
    noise_voltage_density_nv_per_sqrt_hz: float
    bandwidth_hz: float | None
    rms_noise_voltage_v: float | None
    available_noise_power_w: float | None
