"""Reference material exposed as MCP resources."""

# Preferred-value base sets for one decade. Values with the same mantissa in
# any decade are available, e.g. 1.5, 15, 150, 1.5k, 15k, ...
E_SERIES_BASE: dict[str, tuple[float, ...]] = {
    "E6": (1.0, 1.5, 2.2, 3.3, 4.7, 6.8),
    "E12": (1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2),
    "E24": (
        1.0,
        1.1,
        1.2,
        1.3,
        1.5,
        1.6,
        1.8,
        2.0,
        2.2,
        2.4,
        2.7,
        3.0,
        3.3,
        3.6,
        3.9,
        4.3,
        4.7,
        5.1,
        5.6,
        6.2,
        6.8,
        7.5,
        8.2,
        9.1,
    ),
    "E96": (
        1.00,
        1.02,
        1.05,
        1.07,
        1.10,
        1.13,
        1.15,
        1.18,
        1.21,
        1.24,
        1.27,
        1.30,
        1.33,
        1.37,
        1.40,
        1.43,
        1.47,
        1.50,
        1.54,
        1.58,
        1.62,
        1.65,
        1.69,
        1.74,
        1.78,
        1.82,
        1.87,
        1.91,
        1.96,
        2.00,
        2.05,
        2.10,
        2.15,
        2.21,
        2.26,
        2.32,
        2.37,
        2.43,
        2.49,
        2.55,
        2.61,
        2.67,
        2.74,
        2.80,
        2.87,
        2.94,
        3.01,
        3.09,
        3.16,
        3.24,
        3.32,
        3.40,
        3.48,
        3.57,
        3.65,
        3.74,
        3.83,
        3.92,
        4.02,
        4.12,
        4.22,
        4.32,
        4.42,
        4.53,
        4.64,
        4.75,
        4.87,
        4.99,
        5.11,
        5.23,
        5.36,
        5.49,
        5.62,
        5.76,
        5.90,
        6.04,
        6.19,
        6.34,
        6.49,
        6.65,
        6.81,
        6.98,
        7.15,
        7.32,
        7.50,
        7.68,
        7.87,
        8.06,
        8.25,
        8.45,
        8.66,
        8.87,
        9.09,
        9.31,
        9.53,
        9.76,
    ),
}

E_SERIES_NOTE = (
    "Each series lists preferred values for one decade. Any value may be "
    "multiplied by a power of ten (for example 1.5 -> 15 -> 150 -> 1.5k). "
    "EE-Kit selects the smallest listed value that is greater than or equal "
    "to the required resistance; actual parts also have a tolerance."
)

FORMULAS_MD = """# EE-Kit formula reference

EE-Kit uses SI base units in structured results: volts (V), amps (A), ohms,
farads (F), hertz (Hz), seconds (s), watts (W), and kelvin (K). Input names
carry their unit, such as `resistance_ohm` or `supply_voltage_v`.

All models are ideal first-order checks. They are meant to catch reasoning
errors and make assumptions visible, not to replace a simulator, datasheet
review, or hardware measurement.

## Voltage divider

```text
Vout_unloaded = Vin * Rb / (Rt + Rb)
Rb_eff        = Rb || RL = (Rb * RL) / (Rb + RL)   (if a load is present)
Vout          = Vin * Rb_eff / (Rt + Rb_eff)
Vout_min/max  = output with Rt and Rb each varied by the resistor tolerance
                (RL is treated as exact)
I_divider     = Vin / (Rt + Rb_eff)
P_resistor    = I^2 * R = V^2 / R
```

The load-effect warning compares the loaded output with the unloaded output
and fires when the drop exceeds 5%.

## First-order RC filter

```text
fc    = 1 / (2 * pi * R * C)
tau   = R * C
x     = f_test / fc

low-pass:  |H| = 1 / sqrt(1 + x^2),   phase = -atan(x)
high-pass: |H| = x / sqrt(1 + x^2),   phase = +90 deg - atan(x)

gain_dB = 20 * log10(|H|)
```

At `f_test = fc` both filter types have magnitude 0.7071 (-3.01 dB). The
ideal low-pass phase is -45 degrees and the ideal high-pass phase is +45
degrees.

## Op-amp gain

```text
inverting:     Av = -R2 / R1
non-inverting: Av = 1 + R2 / R1
noise gain:    Ng = 1 + R2 / R1
gain_dB:       20 * log10(|Av|)
Vout:          Av * Vin

single-pole model: closed-loop bandwidth = GBW / Ng
```

`R1` is the input resistor and `R2` is the feedback resistor for an inverting
stage. For a non-inverting stage, `R1` is the resistor from the inverting
pin to ground and `R2` is the feedback resistor. Supply-rail checking only
flags a nominal output outside the given rails; it does not model headroom.

## LED series resistor

```text
Vf_total = N * Vf
margin   = Vs - Vf_total
R_req    = margin / I_target

R_select = smallest value in the requested E-series that is >= R_req
           (or the fixed resistor supplied by the caller)

I_actual = margin / R_select
P_R      = I_actual^2 * R_select
```

All LEDs are assumed to be in series and identical. The current-deviation
warning fires when the selected resistor changes current by more than 5%
from the target. The resistor-power warning uses 0.25 W only as a heuristic
threshold; verify the actual package rating and derating.

## ADC quantization

```text
LSB       = FS / 2^N
max_code  = 2^N - 1
code      = clip(floor(Vin / LSB), 0, max_code)
V_quant   = code * LSB
error     = Vin - V_quant
noise_rms = LSB / sqrt(12)
SNR_ideal = 6.02 * N + 1.76 dB     (full-scale sine wave)
```

The default model is an ideal unipolar ADC with saturation at the code
bounds. Differential nonlinearity, integral nonlinearity, reference noise,
clock jitter, and input-driver noise are not included.

## Johnson-Nyquist resistor noise

```text
k    = 1.380649e-23 J/K
e_n  = sqrt(4 * k * T * R)          V/sqrt(Hz)
Vrms = e_n * sqrt(B)                over bandwidth B
Pavail = k * T * B                  available noise power
```

The resistor is assumed to be in thermal equilibrium at a uniform absolute
temperature `T`, observed with an ideal brick-wall bandwidth `B`. Excess
(1/f) noise and amplifier noise are not included.
"""
