"""Pure-Python electronics calculators used by the MCP tools.

These functions do not depend on the MCP runtime, so they can also be imported
and tested directly. Units are SI base units unless a field name says otherwise
(for example ``_ma`` for milliamps or ``_mhz`` for megahertz).
"""

import math
from typing import Literal

from .models import (
    AdcQuantizationResult,
    LedResistorResult,
    OpAmpGainResult,
    RcFilterResult,
    ThermalNoiseResult,
    ToolWarning,
    VoltageDividerResult,
)
from .reference import E_SERIES_BASE

BOLTZMANN_J_PER_K = 1.380649e-23
GLOBAL_LOAD_EFFECT_WARNING_PERCENT = 5.0
LED_CURRENT_DEVIATION_WARNING_PERCENT = 5.0
LED_RESISTOR_POWER_WARNING_W = 0.25


def _require_finite(name: str, value: float) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number.")
    return float(value)


def _require_positive(name: str, value: float) -> float:
    value = _require_finite(name, value)
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero.")
    return value


def _require_non_negative(name: str, value: float) -> float:
    value = _require_finite(name, value)
    if value < 0:
        raise ValueError(f"{name} must be greater than or equal to zero.")
    return value


def _optional_positive(name: str, value: float | None) -> float | None:
    if value is None:
        return None
    return _require_positive(name, value)


def _optional_finite(name: str, value: float | None) -> float | None:
    if value is None:
        return None
    return _require_finite(name, value)


def select_e_series(required_ohm: float, series: str) -> float:
    """Return the smallest preferred value in ``series`` that is >= required_ohm.

    E-series base values are repeated in every decade, so only a small window
    of decades around the required value has to be considered.
    """

    required_ohm = _require_positive("required_ohm", required_ohm)
    try:
        bases = E_SERIES_BASE[series]
    except KeyError:
        supported = ", ".join(E_SERIES_BASE)
        raise ValueError(f"series must be one of: {supported}.") from None

    decade = 10.0 ** math.floor(math.log10(required_ohm))
    candidates = [base * decade for base in bases]
    candidates.extend(base * decade * 10.0 for base in bases)

    # Avoid moving a whole E-series step up merely because binary floating
    # point turned an exact value such as 150 into 150.00000000000003.
    threshold = required_ohm * (1.0 - 1e-12)
    for candidate in sorted(candidates):
        if candidate >= threshold:
            return candidate
    raise ValueError("No E-series value found above the required resistance.")


def calculate_voltage_divider(
    *,
    input_voltage_v: float,
    resistor_top_ohm: float,
    resistor_bottom_ohm: float,
    load_resistance_ohm: float | None = None,
    tolerance_percent: float = 0.0,
) -> VoltageDividerResult:
    """Calculate a two-resistor divider with optional load and tolerance."""

    vin = _require_non_negative("input_voltage_v", input_voltage_v)
    rt = _require_positive("resistor_top_ohm", resistor_top_ohm)
    rb = _require_positive("resistor_bottom_ohm", resistor_bottom_ohm)
    rl = _optional_positive("load_resistance_ohm", load_resistance_ohm)
    tol = _require_non_negative("tolerance_percent", tolerance_percent)
    if tol > 100:
        raise ValueError("tolerance_percent must be between 0 and 100.")

    def output_for(top: float, bottom: float) -> float:
        if rl is None:
            effective_bottom = bottom
        else:
            effective_bottom = bottom * rl / (bottom + rl)
        return vin * effective_bottom / (top + effective_bottom)

    unloaded_output = vin * rb / (rt + rb)
    effective_bottom = rb if rl is None else rb * rl / (rb + rl)
    vout = output_for(rt, rb)
    fraction = tol / 100.0
    output_low = output_for(rt * (1.0 + fraction), rb * (1.0 - fraction))
    output_high = output_for(rt * (1.0 - fraction), rb * (1.0 + fraction))
    vout_min = min(output_low, output_high)
    vout_max = max(output_low, output_high)

    divider_current_a = vin / (rt + effective_bottom) if vin > 0 else 0.0
    load_current_a = vout / rl if rl is not None else None
    load_power_w = vout * vout / rl if rl is not None else None
    top_power_w = divider_current_a * divider_current_a * rt
    bottom_power_w = vout * vout / rb

    warnings: list[ToolWarning] = []
    if rl is not None and unloaded_output > 0:
        load_effect_percent = (unloaded_output - vout) / unloaded_output * 100.0
        if load_effect_percent > GLOBAL_LOAD_EFFECT_WARNING_PERCENT:
            warnings.append(
                ToolWarning(
                    code="LOAD_EFFECT",
                    message=(
                        f"The load reduces the output from {unloaded_output:.4g} V "
                        f"(unloaded) to {vout:.4g} V, a change of "
                        f"{load_effect_percent:.3g}%. Use a lower-value divider or "
                        "a buffer if that drop matters."
                    ),
                )
            )

    formulas = [
        "Vout_unloaded = Vin * Rb / (Rt + Rb)",
        "I_divider = Vin / (Rt + Rb_eff); P_resistor = I^2 * R = V^2 / R",
    ]
    if rl is not None:
        formulas.insert(
            1,
            "Rb_eff = Rb || RL = (Rb * RL) / (Rb + RL); Vout = Vin * Rb_eff / (Rt + Rb_eff)",
        )
    else:
        formulas.insert(1, "Vout = Vin * Rb / (Rt + Rb)")
    formulas.append(
        "Vout_min/max use Rt and Rb each varied by +/- tolerance_percent with RL fixed (if present)"
    )

    assumptions = [
        "The source is an ideal, stiff voltage source; resistors are ideal.",
        "Tolerance is a percentage applied independently to both divider resistors; "
        "the load resistance, if any, is treated as exact.",
        "The load is modeled as a constant resistance in parallel with the bottom "
        "resistor; a real load may not be resistive.",
        "Resistor tolerance is the only variation considered; temperature, voltage "
        "coefficient, aging, and self-heating are not included.",
        "The LOAD_EFFECT warning is raised when loading changes the output by more "
        f"than {GLOBAL_LOAD_EFFECT_WARNING_PERCENT:g}%.",
    ]

    return VoltageDividerResult(
        input_voltage_v=vin,
        top_resistance_ohm=rt,
        bottom_resistance_ohm=rb,
        load_resistance_ohm=rl,
        tolerance_percent=tol,
        loaded=rl is not None,
        effective_bottom_resistance_ohm=effective_bottom,
        output_voltage_v=vout,
        output_voltage_min_v=vout_min,
        output_voltage_max_v=vout_max,
        divider_current_ma=divider_current_a * 1000.0,
        load_current_ma=None if load_current_a is None else load_current_a * 1000.0,
        load_power_w=load_power_w,
        top_resistor_power_w=top_power_w,
        bottom_resistor_power_w=bottom_power_w,
        formula=formulas,
        assumptions=assumptions,
        warnings=warnings,
    )


def calculate_rc_filter(
    *,
    resistance_ohm: float | None = None,
    capacitance_f: float | None = None,
    cutoff_hz: float | None = None,
    filter_type: Literal["lowpass", "highpass"] = "lowpass",
    test_frequency_hz: float | None = None,
) -> RcFilterResult:
    """Calculate a first-order RC filter; supply exactly two of R, C, and fc."""

    if sum(value is not None for value in (resistance_ohm, capacitance_f, cutoff_hz)) != 2:
        raise ValueError("Provide exactly two of resistance_ohm, capacitance_f, and cutoff_hz.")
    if filter_type not in ("lowpass", "highpass"):
        raise ValueError("filter_type must be 'lowpass' or 'highpass'.")

    r = _optional_positive("resistance_ohm", resistance_ohm)
    c = _optional_positive("capacitance_f", capacitance_f)
    fc = _optional_positive("cutoff_hz", cutoff_hz)
    f_test = _optional_positive("test_frequency_hz", test_frequency_hz)

    if r is not None and c is not None:
        fc = 1.0 / (2.0 * math.pi * r * c)
    elif r is not None and fc is not None:
        c = 1.0 / (2.0 * math.pi * r * fc)
    elif c is not None and fc is not None:
        r = 1.0 / (2.0 * math.pi * c * fc)
    else:  # pragma: no cover - guarded by the exactly-two check
        raise ValueError("Provide exactly two of resistance_ohm, capacitance_f, and cutoff_hz.")

    assert r is not None and c is not None and fc is not None
    tau = r * c

    magnitude: float | None = None
    gain_db: float | None = None
    phase_deg: float | None = None
    if f_test is not None:
        ratio = f_test / fc
        if filter_type == "lowpass":
            magnitude = 1.0 / math.hypot(1.0, ratio)
            phase_deg = -math.degrees(math.atan(ratio))
        else:
            magnitude = ratio / math.hypot(1.0, ratio)
            phase_deg = 90.0 - math.degrees(math.atan(ratio))
        if magnitude == 0.0:
            raise ValueError("test_frequency_hz / cutoff_hz is too large to represent gain in dB.")
        gain_db = 20.0 * math.log10(magnitude)

    formulas = [
        "fc = 1 / (2 * pi * R * C)",
        "tau = R * C; x = f_test / fc",
    ]
    if filter_type == "lowpass":
        formulas.append("|H| = 1 / sqrt(1 + x^2); phase = -atan(x)")
    else:
        formulas.append("|H| = x / sqrt(1 + x^2); phase = 90 deg - atan(x)")
    formulas.append("gain_dB = 20 * log10(|H|)")

    return RcFilterResult(
        resistance_ohm=r,
        capacitance_f=c,
        cutoff_hz=fc,
        time_constant_s=tau,
        filter_type=filter_type,
        test_frequency_hz=f_test,
        gain_magnitude=magnitude,
        gain_db=gain_db,
        phase_deg=phase_deg,
        formula=formulas,
        assumptions=[
            "A first-order RC network driven by an ideal voltage source with an unloaded output.",
            "Resistor and capacitor are ideal; source impedance, load impedance, "
            "capacitor ESR/ESL, and parasitics are ignored.",
            "The cutoff frequency is the -3.01 dB magnitude point; at fc the "
            "low-pass phase is -45 degrees and the high-pass phase is +45 degrees.",
            "The response is small-signal and linear; component tolerances are not included.",
        ],
        warnings=[],
    )


def calculate_opamp_gain(
    *,
    topology: Literal["inverting", "non-inverting"],
    r1_ohm: float,
    r2_ohm: float,
    input_voltage_v: float | None = None,
    gain_bandwidth_product_mhz: float | None = None,
    positive_supply_v: float | None = None,
    negative_supply_v: float | None = None,
) -> OpAmpGainResult:
    """Calculate ideal op-amp gain, noise gain, and optional checks."""

    if topology not in ("inverting", "non-inverting"):
        raise ValueError("topology must be 'inverting' or 'non-inverting'.")
    r1 = _require_positive("r1_ohm", r1_ohm)
    r2 = _require_positive("r2_ohm", r2_ohm)
    vin = _optional_finite("input_voltage_v", input_voltage_v)
    gbw_mhz = _optional_positive("gain_bandwidth_product_mhz", gain_bandwidth_product_mhz)
    vpos = _optional_finite("positive_supply_v", positive_supply_v)
    vneg = _optional_finite("negative_supply_v", negative_supply_v)
    if vpos is not None and vneg is not None and vpos <= vneg:
        raise ValueError("positive_supply_v must be greater than negative_supply_v.")

    if topology == "inverting":
        signal_gain = -r2 / r1
    else:
        signal_gain = 1.0 + r2 / r1
    noise_gain = 1.0 + r2 / r1
    gain_db = 20.0 * math.log10(abs(signal_gain))
    output_voltage = None if vin is None else signal_gain * vin
    bandwidth_hz = None if gbw_mhz is None else gbw_mhz * 1e6 / noise_gain

    warnings: list[ToolWarning] = []
    if output_voltage is not None and vpos is not None and vneg is not None:
        if output_voltage > vpos:
            warnings.append(
                ToolWarning(
                    code="OUTPUT_EXCEEDS_RAILS",
                    message=(
                        f"Nominal output {output_voltage:.4g} V is above the positive "
                        f"supply rail {vpos:.4g} V; the stage cannot produce this "
                        "output linearly."
                    ),
                )
            )
        elif output_voltage < vneg:
            warnings.append(
                ToolWarning(
                    code="OUTPUT_EXCEEDS_RAILS",
                    message=(
                        f"Nominal output {output_voltage:.4g} V is below the negative "
                        f"supply rail {vneg:.4g} V; the stage cannot produce this "
                        "output linearly."
                    ),
                )
            )

    if topology == "inverting":
        formulas = [
            "inverting: Av = -R2 / R1",
            "noise gain Ng = 1 + R2 / R1",
        ]
    else:
        formulas = [
            "non-inverting: Av = 1 + R2 / R1",
            "noise gain Ng = 1 + R2 / R1",
        ]
    formulas.extend(
        [
            "gain_dB = 20 * log10(|Av|); Vout = Av * Vin",
            "single-pole model: closed-loop bandwidth = GBW / Ng",
        ]
    )

    assumptions = [
        "Ideal op-amp with negative feedback and linear operation; input bias "
        "currents, offset voltage, finite open-loop gain, and output impedance are "
        "ignored.",
        "R1 is the input resistor and R2 is the feedback resistor for an inverting "
        "stage; for a non-inverting stage R1 goes from the inverting input to ground "
        "and R2 is the feedback resistor.",
        "Resistors are exact; their tolerances are not included.",
        "No slew-rate limit, capacitive-load instability, or frequency-dependent "
        "feedback network is modeled.",
    ]
    if gbw_mhz is not None:
        assumptions.append(
            "Closed-loop bandwidth uses a single-pole op-amp model (GBW / noise gain) "
            "and is a small-signal estimate."
        )
    if vpos is not None and vneg is not None:
        assumptions.append(
            "The rail check only flags a nominal output outside the supply rails; "
            "output headroom and load current limits are not included."
        )

    return OpAmpGainResult(
        topology=topology,
        r1_ohm=r1,
        r2_ohm=r2,
        input_voltage_v=vin,
        signal_gain_v_per_v=signal_gain,
        gain_db=gain_db,
        noise_gain_v_per_v=noise_gain,
        gain_bandwidth_product_mhz=gbw_mhz,
        closed_loop_bandwidth_hz=bandwidth_hz,
        output_voltage_v=output_voltage,
        positive_supply_v=vpos,
        negative_supply_v=vneg,
        formula=formulas,
        assumptions=assumptions,
        warnings=warnings,
    )


def calculate_led_resistor(
    *,
    supply_voltage_v: float,
    forward_voltage_per_led_v: float,
    target_current_ma: float,
    led_count: int = 1,
    resistor_series: Literal["E6", "E12", "E24", "E96"] = "E12",
    resistor_ohm: float | None = None,
) -> LedResistorResult:
    """Calculate a series LED current-limiting resistor."""

    vs = _require_positive("supply_voltage_v", supply_voltage_v)
    vf = _require_positive("forward_voltage_per_led_v", forward_voltage_per_led_v)
    target_ma = _require_positive("target_current_ma", target_current_ma)
    if not isinstance(led_count, int) or isinstance(led_count, bool) or led_count < 1:
        raise ValueError("led_count must be a positive integer.")
    if resistor_series not in E_SERIES_BASE:
        supported = ", ".join(E_SERIES_BASE)
        raise ValueError(f"resistor_series must be one of: {supported}.")

    total_vf = led_count * vf
    margin = vs - total_vf
    if margin <= 0:
        raise ValueError(
            f"supply_voltage_v ({vs:g} V) must be greater than the total series LED "
            f"forward voltage ({total_vf:g} V)."
        )

    target_current_a = target_ma / 1000.0
    required_ohm = margin / target_current_a
    if resistor_ohm is not None:
        selected_ohm = _require_positive("resistor_ohm", resistor_ohm)
        series_used = None
    else:
        selected_ohm = select_e_series(required_ohm, resistor_series)
        series_used = resistor_series

    actual_current_a = margin / selected_ohm
    actual_current_ma = actual_current_a * 1000.0
    deviation_percent = (actual_current_ma - target_ma) / target_ma * 100.0
    power_w = actual_current_a * actual_current_a * selected_ohm

    warnings: list[ToolWarning] = []
    if actual_current_ma > target_ma + 1e-9:
        warnings.append(
            ToolWarning(
                code="CURRENT_EXCEEDS_TARGET",
                message=(
                    f"Actual current {actual_current_ma:.4g} mA exceeds the target "
                    f"{target_ma:.4g} mA with the chosen resistor. Increase the "
                    "resistance or reduce the supply voltage."
                ),
            )
        )
    if abs(deviation_percent) > LED_CURRENT_DEVIATION_WARNING_PERCENT:
        warnings.append(
            ToolWarning(
                code="CURRENT_DEVIATION",
                message=(
                    f"The selected resistor changes the current by "
                    f"{deviation_percent:+.3g}% relative to the target. Consider a "
                    "finer E-series, a different supply, or a trim if that matters."
                ),
            )
        )
    if power_w > LED_RESISTOR_POWER_WARNING_W:
        warnings.append(
            ToolWarning(
                code="RESISTOR_POWER",
                message=(
                    f"The resistor dissipates {power_w:.4g} W. The 0.25 W threshold "
                    "used here is only a heuristic; verify the actual package power "
                    "rating and derating."
                ),
            )
        )

    if resistor_ohm is None:
        selection_formula = f"R_select = smallest {resistor_series} value >= R_req"
    else:
        selection_formula = "R_select = fixed resistor supplied by the caller"
    formulas = [
        "Vf_total = N * Vf; margin = Vs - Vf_total",
        "R_req = margin / I_target; I_target[A] = target_current_ma / 1000",
        selection_formula,
        "I_actual = margin / R_select; P_R = I_actual^2 * R_select",
    ]

    assumptions = [
        "Identical LEDs are connected in series and all share the same forward "
        "voltage at the operating current.",
        "The LED forward voltage is fixed at the supplied value; its dynamic "
        "resistance and temperature/current dependence are ignored.",
        "The supply is ideal and LED forward voltages are exact; LED and resistor "
        "tolerances are not included.",
        "The resistor value must still be chosen for available power rating, "
        "voltage rating, and physical size.",
    ]
    if resistor_ohm is None:
        assumptions.append(
            "The selected resistor is the smallest preferred value in the requested "
            "E-series that is greater than or equal to the required resistance."
        )
    else:
        assumptions.append(
            "A fixed resistor was supplied, so no standard-value selection was performed."
        )
    assumptions.append(
        "Warnings use a 5% current-deviation threshold and a 0.25 W resistor-power "
        "heuristic; verify the LED current rating and resistor power rating."
    )

    return LedResistorResult(
        supply_voltage_v=vs,
        forward_voltage_per_led_v=vf,
        led_count=led_count,
        target_current_ma=target_ma,
        total_forward_voltage_v=total_vf,
        voltage_margin_v=margin,
        required_resistance_ohm=required_ohm,
        selected_resistance_ohm=selected_ohm,
        series_used=series_used,
        actual_current_ma=actual_current_ma,
        current_deviation_percent=deviation_percent,
        resistor_power_w=power_w,
        formula=formulas,
        assumptions=assumptions,
        warnings=warnings,
    )


def calculate_adc_quantization(
    *,
    bits: int,
    full_scale_voltage_v: float,
    input_voltage_v: float | None = None,
) -> AdcQuantizationResult:
    """Calculate ideal unipolar ADC quantization metrics."""

    if not isinstance(bits, int) or isinstance(bits, bool) or not 1 <= bits <= 32:
        raise ValueError("bits must be an integer between 1 and 32.")
    full_scale = _require_positive("full_scale_voltage_v", full_scale_voltage_v)
    vin = _optional_finite("input_voltage_v", input_voltage_v)

    max_code = (1 << bits) - 1
    lsb = full_scale / (1 << bits)
    noise_rms = lsb / math.sqrt(12.0)
    ideal_snr_db = 6.02 * bits + 1.76

    code: int | None = None
    quantized: float | None = None
    error: float | None = None
    warnings: list[ToolWarning] = []
    if vin is not None:
        if vin < 0:
            code = 0
            warnings.append(
                ToolWarning(
                    code="INPUT_BELOW_RANGE",
                    message=(
                        f"Input {vin:.6g} V is below the 0 V lower code boundary and "
                        "has been clipped to code 0."
                    ),
                )
            )
        elif vin > full_scale:
            code = max_code
            warnings.append(
                ToolWarning(
                    code="INPUT_ABOVE_RANGE",
                    message=(
                        f"Input {vin:.6g} V is above the full-scale range "
                        f"{full_scale:.6g} V and has been clipped to code {max_code}."
                    ),
                )
            )
        else:
            code = min(math.floor(vin / lsb), max_code)
        quantized = code * lsb
        error = vin - quantized

    return AdcQuantizationResult(
        bits=bits,
        full_scale_voltage_v=full_scale,
        max_code=max_code,
        lsb_v=lsb,
        quantization_noise_rms_v=noise_rms,
        ideal_snr_db=ideal_snr_db,
        input_voltage_v=vin,
        code=code,
        quantized_voltage_v=quantized,
        quantization_error_v=error,
        formula=[
            "LSB = FS / 2^N; max_code = 2^N - 1",
            "code = clip(floor(Vin / LSB), 0, max_code); V_quant = code * LSB",
            "quantization_error = Vin - V_quant",
            "noise_rms = LSB / sqrt(12)",
            "SNR_ideal = 6.02 * N + 1.76 dB (full-scale sine wave)",
        ],
        assumptions=[
            "Ideal unipolar ADC with code 0 at 0 V and full-scale span equal to "
            "full_scale_voltage_v; inputs outside the span saturate at the code bounds.",
            "The output code is floor(Vin / LSB), clipped to 0..max_code; this is a "
            "nominal conversion rule, not a model of a specific converter's transfer "
            "function.",
            "Quantization error is modeled as uniform white noise over one LSB; DNL, "
            "INL, reference noise, clock jitter, and input-driver noise are ignored.",
            "The SNR formula is the ideal full-scale sine-wave value; it is not a "
            "measured dynamic-range specification.",
        ],
        warnings=warnings,
    )


def calculate_thermal_noise(
    *,
    resistance_ohm: float,
    temperature_k: float = 300.0,
    bandwidth_hz: float | None = None,
) -> ThermalNoiseResult:
    """Calculate Johnson-Nyquist resistor noise."""

    r = _require_positive("resistance_ohm", resistance_ohm)
    temperature = _require_positive("temperature_k", temperature_k)
    bandwidth = _optional_positive("bandwidth_hz", bandwidth_hz)

    density = math.sqrt(4.0 * BOLTZMANN_J_PER_K * temperature * r)
    rms = None if bandwidth is None else density * math.sqrt(bandwidth)
    power = None if bandwidth is None else BOLTZMANN_J_PER_K * temperature * bandwidth

    formulas = [
        "k = 1.380649e-23 J/K",
        "e_n = sqrt(4 * k * T * R)  [V/sqrt(Hz)]",
    ]
    if bandwidth is not None:
        formulas.extend(
            [
                "Vrms = e_n * sqrt(B)",
                "P_available = k * T * B",
            ]
        )

    return ThermalNoiseResult(
        resistance_ohm=r,
        temperature_k=temperature,
        noise_voltage_density_v_per_sqrt_hz=density,
        noise_voltage_density_nv_per_sqrt_hz=density * 1e9,
        bandwidth_hz=bandwidth,
        rms_noise_voltage_v=rms,
        available_noise_power_w=power,
        formula=formulas,
        assumptions=[
            "The resistor is in thermal equilibrium at a uniform absolute temperature T (kelvin).",
            "Johnson-Nyquist (thermal) noise is white over the stated ideal "
            "brick-wall bandwidth; excess 1/f noise and amplifier noise are ignored.",
            "The density is one-sided in V/sqrt(Hz) and the available noise power "
            "is the power deliverable to a matched load over the bandwidth.",
            "The temperature is absolute, not degrees Celsius; 300 K is used by "
            "default for a room-temperature estimate.",
        ],
        warnings=[],
    )
