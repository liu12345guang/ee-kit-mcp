"""MCP server exposing EE-Kit calculators."""

from collections.abc import Callable
from typing import Annotated, Any, Literal, TypeVar

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import __version__
from .calculators import (
    calculate_adc_quantization,
    calculate_led_resistor,
    calculate_opamp_gain,
    calculate_rc_filter,
    calculate_thermal_noise,
    calculate_voltage_divider,
)
from .models import (
    AdcQuantizationResult,
    CalculationResult,
    LedResistorResult,
    OpAmpGainResult,
    RcFilterResult,
    ThermalNoiseResult,
    VoltageDividerResult,
)
from .reference import E_SERIES_BASE, E_SERIES_NOTE, FORMULAS_MD

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)

server = MCPServer(
    "ee-kit",
    title="EE-Kit",
    description=("Deterministic, assumption-aware electronics calculators for AI agents."),
    instructions=(
        "EE-Kit provides deterministic, assumption-aware electronics calculations. "
        "Use these tools when component values or unit conversions matter instead "
        "of doing arithmetic in your head. Pass SI base units in the named "
        "arguments (V, A, ohm, F, Hz, K). Each tool returns a structured result "
        "with formulas, assumptions, and warnings. Always surface the formulas, "
        "assumptions, and warnings to the user; do not treat ideal results as a "
        "design sign-off. The models are first-order checks, not a replacement for "
        "SPICE simulation, datasheet verification, breadboarding, or a qualified "
        "design review."
    ),
    version=__version__,
)

T = TypeVar("T", bound=CalculationResult)


def _call(calculator: Callable[..., T], /, **kwargs: Any) -> T:
    """Run a calculator and turn validation failures into model-visible errors."""

    try:
        return calculator(**kwargs)
    except ValueError as exc:
        raise ToolError(str(exc)) from exc


@server.tool(
    name="voltage_divider",
    title="Voltage divider",
    annotations=READ_ONLY,
)
def voltage_divider(
    input_voltage_v: Annotated[
        float,
        Field(ge=0, description="Input voltage in volts (DC or RMS)."),
    ],
    resistor_top_ohm: Annotated[
        float,
        Field(gt=0, description="Resistance from the input node to the output node, in ohms."),
    ],
    resistor_bottom_ohm: Annotated[
        float,
        Field(gt=0, description="Resistance from the output node to ground, in ohms."),
    ],
    load_resistance_ohm: Annotated[
        float,
        Field(
            gt=0,
            description=(
                "Optional load resistance in parallel with the bottom resistor, in "
                "ohms. Omit it for an unloaded divider."
            ),
        ),
    ]
    | None = None,
    tolerance_percent: Annotated[
        float,
        Field(
            ge=0,
            le=100,
            description=(
                "Resistor tolerance in percent, applied independently to both "
                "divider resistors for the min/max outputs. Default 0."
            ),
        ),
    ] = 0.0,
) -> VoltageDividerResult:
    """Calculate a loaded or unloaded two-resistor voltage divider.

    Returns nominal output voltage, output tolerance extremes, divider current,
    optional load current/power, and resistor power. A resistive load is placed in
    parallel with the bottom resistor. A LOAD_EFFECT warning is returned when the
    load changes the output by more than 5% compared with the unloaded case.
    """

    return _call(
        calculate_voltage_divider,
        input_voltage_v=input_voltage_v,
        resistor_top_ohm=resistor_top_ohm,
        resistor_bottom_ohm=resistor_bottom_ohm,
        load_resistance_ohm=load_resistance_ohm,
        tolerance_percent=tolerance_percent,
    )


@server.tool(
    name="rc_filter",
    title="First-order RC filter",
    annotations=READ_ONLY,
)
def rc_filter(
    resistance_ohm: Annotated[
        float,
        Field(gt=0, description="Series resistance in ohms. Supply exactly two of R, C, and fc."),
    ]
    | None = None,
    capacitance_f: Annotated[
        float,
        Field(gt=0, description="Capacitance in farads. Supply exactly two of R, C, and fc."),
    ]
    | None = None,
    cutoff_hz: Annotated[
        float,
        Field(gt=0, description="Cutoff frequency in hertz. Supply exactly two of R, C, and fc."),
    ]
    | None = None,
    filter_type: Annotated[
        Literal["lowpass", "highpass"],
        Field(description="Filter type: lowpass or highpass. Default lowpass."),
    ] = "lowpass",
    test_frequency_hz: Annotated[
        float,
        Field(
            gt=0,
            description=(
                "Optional frequency at which to calculate ideal magnitude, dB gain, "
                "and phase, in hertz."
            ),
        ),
    ]
    | None = None,
) -> RcFilterResult:
    """Calculate a first-order RC filter from exactly two of R, C, and fc.

    Returns all three parameters, the time constant, and, when test_frequency_hz is
    supplied, the ideal small-signal magnitude and phase. The circuit is an
    unloaded first-order RC section with an ideal source.
    """

    return _call(
        calculate_rc_filter,
        resistance_ohm=resistance_ohm,
        capacitance_f=capacitance_f,
        cutoff_hz=cutoff_hz,
        filter_type=filter_type,
        test_frequency_hz=test_frequency_hz,
    )


@server.tool(
    name="opamp_gain",
    title="Op-amp gain",
    annotations=READ_ONLY,
)
def opamp_gain(
    topology: Annotated[
        Literal["inverting", "non-inverting"],
        Field(description="Amplifier topology."),
    ],
    r1_ohm: Annotated[
        float,
        Field(
            gt=0,
            description=(
                "Inverting: input resistor. Non-inverting: resistor from the "
                "inverting input to ground. In ohms."
            ),
        ),
    ],
    r2_ohm: Annotated[
        float,
        Field(gt=0, description="Feedback resistor from output to inverting input, in ohms."),
    ],
    input_voltage_v: Annotated[
        float,
        Field(
            description=(
                "Optional input voltage in volts. When supplied, nominal output "
                "voltage and the optional rail check are computed."
            ),
        ),
    ]
    | None = None,
    gain_bandwidth_product_mhz: Annotated[
        float,
        Field(
            gt=0,
            description=(
                "Optional op-amp gain-bandwidth product in MHz, used for a "
                "single-pole closed-loop bandwidth estimate."
            ),
        ),
    ]
    | None = None,
    positive_supply_v: Annotated[
        float,
        Field(
            description=(
                "Optional positive supply rail in volts. Provide both rails to "
                "check whether the nominal output is outside them."
            ),
        ),
    ]
    | None = None,
    negative_supply_v: Annotated[
        float,
        Field(description="Optional negative supply rail in volts."),
    ]
    | None = None,
) -> OpAmpGainResult:
    """Calculate ideal inverting or non-inverting op-amp gain and checks.

    Returns signal gain (signed for an inverting stage), magnitude gain in dB,
    noise gain, optional output voltage, optional single-pole closed-loop
    bandwidth, and an optional supply-rail excursion warning. Supply-rail checking
    is only a nominal outside-the-rails check, not a headroom model.
    """

    return _call(
        calculate_opamp_gain,
        topology=topology,
        r1_ohm=r1_ohm,
        r2_ohm=r2_ohm,
        input_voltage_v=input_voltage_v,
        gain_bandwidth_product_mhz=gain_bandwidth_product_mhz,
        positive_supply_v=positive_supply_v,
        negative_supply_v=negative_supply_v,
    )


@server.tool(
    name="led_resistor",
    title="LED series resistor",
    annotations=READ_ONLY,
)
def led_resistor(
    supply_voltage_v: Annotated[
        float,
        Field(gt=0, description="Supply voltage in volts."),
    ],
    forward_voltage_per_led_v: Annotated[
        float,
        Field(gt=0, description="Forward voltage of one LED at the operating current, in volts."),
    ],
    target_current_ma: Annotated[
        float,
        Field(gt=0, description="Desired LED current in milliamps."),
    ],
    led_count: Annotated[
        int,
        Field(
            ge=1,
            description="Number of identical LEDs in series. Default 1.",
        ),
    ] = 1,
    resistor_series: Annotated[
        Literal["E6", "E12", "E24", "E96"],
        Field(
            description="Preferred-value series used when no fixed resistor is given. Default E12."
        ),
    ] = "E12",
    resistor_ohm: Annotated[
        float,
        Field(
            gt=0,
            description=(
                "Optional fixed resistor in ohms. If supplied, it is used instead of "
                "selecting the next E-series value."
            ),
        ),
    ]
    | None = None,
) -> LedResistorResult:
    """Calculate a series LED current-limiting resistor.

    Computes the required resistance, optionally selects the next higher value in
    an E-series, then returns the actual current, current deviation, and resistor
    power. Warnings flag current above target, more than 5% deviation, or more than
    0.25 W dissipation (a heuristic; verify the real rating).
    """

    return _call(
        calculate_led_resistor,
        supply_voltage_v=supply_voltage_v,
        forward_voltage_per_led_v=forward_voltage_per_led_v,
        target_current_ma=target_current_ma,
        led_count=led_count,
        resistor_series=resistor_series,
        resistor_ohm=resistor_ohm,
    )


@server.tool(
    name="adc_quantization",
    title="ADC quantization",
    annotations=READ_ONLY,
)
def adc_quantization(
    bits: Annotated[
        int,
        Field(ge=1, le=32, description="ADC resolution in bits."),
    ],
    full_scale_voltage_v: Annotated[
        float,
        Field(
            gt=0,
            description="Unipolar full-scale input span in volts (code 0 at 0 V).",
        ),
    ],
    input_voltage_v: Annotated[
        float,
        Field(
            description=(
                "Optional input voltage in volts. When supplied, returns the "
                "saturated code, quantized voltage, and error."
            ),
        ),
    ]
    | None = None,
) -> AdcQuantizationResult:
    """Calculate ideal unipolar ADC quantization metrics.

    Returns LSB, max code, quantization-noise RMS, ideal full-scale-sine SNR, and
    optional code/quantized voltage/error for an input. The converter is treated
    as ideal; out-of-range inputs are clipped with a warning.
    """

    return _call(
        calculate_adc_quantization,
        bits=bits,
        full_scale_voltage_v=full_scale_voltage_v,
        input_voltage_v=input_voltage_v,
    )


@server.tool(
    name="thermal_noise",
    title="Thermal noise",
    annotations=READ_ONLY,
)
def thermal_noise(
    resistance_ohm: Annotated[
        float,
        Field(gt=0, description="Resistance in ohms."),
    ],
    temperature_k: Annotated[
        float,
        Field(gt=0, description="Absolute temperature in kelvin. Default 300 K."),
    ] = 300.0,
    bandwidth_hz: Annotated[
        float,
        Field(
            gt=0,
            description=(
                "Optional noise bandwidth in hertz. When supplied, returns RMS noise "
                "voltage and available noise power."
            ),
        ),
    ]
    | None = None,
) -> ThermalNoiseResult:
    """Calculate Johnson-Nyquist thermal noise of a resistor.

    Returns one-sided voltage-noise density in V/sqrt(Hz) and nV/sqrt(Hz), plus
    optional RMS noise voltage and available noise power over the given bandwidth.
    The resistor is at a uniform absolute temperature; excess 1/f noise and
    amplifier noise are excluded.
    """

    return _call(
        calculate_thermal_noise,
        resistance_ohm=resistance_ohm,
        temperature_k=temperature_k,
        bandwidth_hz=bandwidth_hz,
    )


@server.resource(
    "ee-kit://reference/formulas",
    name="formula_reference",
    title="EE-Kit formula reference",
    description="Formulas, unit conventions, and model boundaries used by EE-Kit tools.",
    mime_type="text/markdown",
)
def formula_reference() -> str:
    """Return the electronics formula reference."""

    return FORMULAS_MD


@server.resource(
    "ee-kit://reference/e-series",
    name="e_series_reference",
    title="Preferred resistor values",
    description="E6, E12, E24, and E96 base values for one decade.",
    mime_type="application/json",
)
def e_series_reference() -> dict[str, Any]:
    """Return preferred-value base sets used by the LED resistor tool."""

    return {
        "note": E_SERIES_NOTE,
        "series": {name: list(values) for name, values in E_SERIES_BASE.items()},
    }


def main() -> None:
    """Run EE-Kit over stdio."""

    server.run()


if __name__ == "__main__":
    main()
