# EE-Kit MCP

**Deterministic, assumption-aware electronics calculators for AI agents.**

[English](README.md) | [简体中文](README.zh-CN.md)

[![CI](https://github.com/liu12345guang/ee-kit-mcp/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/liu12345guang/ee-kit-mcp/actions/workflows/ci.yml)

EE-Kit is a local [Model Context Protocol](https://modelcontextprotocol.io/) (MCP)
server that gives LLM clients six focused electronics calculators. Instead of
doing component arithmetic in its head, an agent calls a read-only tool and gets
typed numbers **plus the formulas, assumptions, and warnings** behind them.

## Why this exists

LLM agents are useful at choosing an approach and explaining a circuit, but they
can slip on unit conversions, parallel resistances, standard resistor values,
and hidden assumptions. A calculator that returns only a number fixes the
arithmetic but hides when the model no longer applies. EE-Kit is designed for
the other half too:

- **Deterministic math** in Python, not mental arithmetic.
- **Structured output** with formulas, assumptions, and machine-readable warning
  codes.
- **Read-only tools** (`readOnlyHint: true`, `openWorldHint: false`); the current
  server has no writes, network access, or external services.
- **Small, reviewable scope**: six focused checks that are easy to test and easy
  to explain.
- **A real MCP interface**: stdio transport, typed JSON Schema inputs, structured
  results, two reference resources, and tests that exercise both in-memory and
  subprocess launch paths.

## Tools

All inputs and outputs use SI base units unless a field name says otherwise
(`_ma` means milliamps, `_mhz` means megahertz, `_mohm` would mean milliohms).
Every tool result contains `formula`, `assumptions`, and `warnings`.

| Tool | What it calculates | Notable behavior |
| --- | --- | --- |
| `voltage_divider` | Loaded or unloaded two-resistor divider, tolerance extremes, currents, resistor power | Optional resistive load; warns when loading changes the output by more than 5% |
| `rc_filter` | First-order RC cutoff, time constant, and optional magnitude/phase | Requires exactly two of `resistance_ohm`, `capacitance_f`, and `cutoff_hz`; low-pass or high-pass |
| `opamp_gain` | Inverting/non-inverting signal gain, gain in dB, noise gain, optional bandwidth, nominal output | Optional single-pole GBW estimate and supply-rail excursion warning |
| `led_resistor` | Series LED current-limiting resistor and resulting current | Fixed resistor or next higher E6/E12/E24/E96 value; warns on over-current, more than 5% current deviation, or more than 0.25 W dissipation |
| `adc_quantization` | LSB, ideal quantization-noise RMS, full-scale-sine SNR, optional code conversion | Ideal unipolar saturating ADC; warns when an input is clipped |
| `thermal_noise` | Resistor voltage-noise density, optional RMS noise and available noise power | Uniform-temperature Johnson-Nyquist model with a brick-wall bandwidth |

The result models are ordinary Pydantic models, so clients receive both a
readable JSON text payload and `structuredContent` with a schema.

### Resources

| URI | Content |
| --- | --- |
| `ee-kit://reference/formulas` | Unit conventions, formulas, and model boundaries for all six tools |
| `ee-kit://reference/e-series` | E6, E12, E24, and E96 preferred values for one decade |

## Quick start

Requirements: Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/liu12345guang/ee-kit-mcp.git
cd ee-kit-mcp
uv sync
uv run ee-kit-mcp
```

`uv run ee-kit-mcp` starts the server over stdio. It waits silently for the host
to speak first, so a blank terminal means it started correctly. Press `Ctrl+C`
to stop it. Nothing is published to PyPI yet; these instructions use the
repository checkout.

### Connect an MCP host

Use an **absolute** path to the checkout. A generic host configuration looks
like this:

```json
{
  "mcpServers": {
    "ee-kit": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/ee-kit-mcp",
        "run",
        "ee-kit-mcp"
      ]
    }
  }
}
```

On Windows, forward slashes in the path are easiest:

```json
{
  "mcpServers": {
    "ee-kit": {
      "command": "uv",
      "args": [
        "--directory",
        "D:/Eletronic_Learning/projects/ee-kit-mcp",
        "run",
        "ee-kit-mcp"
      ]
    }
  }
}
```

Claude Desktop and Cursor use the `mcpServers` shape above. VS Code uses a
`servers` object and adds `"type": "stdio"` to the entry. The host launches the
server from its own working directory, so relative paths are a common failure
mode. Fully quit and reopen the host after changing its configuration.

### Example

Calling `voltage_divider` with a 12 V input, 10 kOhm top and bottom resistors,
1% tolerance, and no load returns:

```json
{
  "output_voltage_v": 6.0,
  "output_voltage_min_v": 5.94,
  "output_voltage_max_v": 6.06,
  "divider_current_ma": 0.6,
  "warnings": []
}
```

The real result also includes `formula`, `assumptions`, power values, and the
other typed fields.

## Formulas and model boundaries

### Voltage divider

```text
Vout = Vin * Rb_eff / (Rt + Rb_eff)
Rb_eff = Rb                 (no load)
Rb_eff = Rb || RL           (resistive load)
Vout_min/max = output with Rt and Rb each varied by the resistor tolerance
```

The tolerance calculation varies both divider resistors independently and treats
the load as exact. It does not model temperature, aging, voltage coefficient, or
self-heating.

### First-order RC filter

```text
fc = 1 / (2 * pi * R * C)
tau = R * C
```

Pass exactly two of `resistance_ohm`, `capacitance_f`, and `cutoff_hz` to solve
for the third. The optional test frequency returns ideal magnitude, dB gain, and
phase for an unloaded first-order section. Source impedance, load impedance, and
parasitics are ignored.

### Op-amp gain

```text
inverting:     Av = -R2 / R1
non-inverting: Av = 1 + R2 / R1
noise gain:    Ng = 1 + R2 / R1
bandwidth:     GBW / Ng   (single-pole model)
```

The rail check only flags a nominal output outside the two supply rails. It does
not model output-swing headroom, current limits, slew rate, or capacitive-load
stability.

### LED series resistor

```text
R_req = (Vs - N * Vf) / I_target
R_select = smallest requested E-series value >= R_req
I_actual = (Vs - N * Vf) / R_select
P_R = I_actual^2 * R_select
```

If a caller supplies a fixed resistor, that value is used instead of a standard
selection. The LEDs are treated as identical, series-connected, and having a
fixed forward voltage at the operating point.

### ADC quantization

```text
LSB = FS / 2^N
code = clip(floor(Vin / LSB), 0, 2^N - 1)
noise_rms = LSB / sqrt(12)
SNR_ideal = 6.02 * N + 1.76 dB
```

This is an ideal unipolar converter. DNL, INL, reference noise, clock jitter, and
input-driver noise are not modeled. `SNR_ideal` is the full-scale sine-wave
formula, not a measured data-sheet value.

### Johnson-Nyquist noise

```text
e_n = sqrt(4 * k * T * R)
Vrms = e_n * sqrt(B)
P_available = k * T * B
k = 1.380649e-23 J/K
```

The resistor is at a uniform absolute temperature. Excess 1/f noise and
amplifier noise are excluded.

### What EE-Kit is not

EE-Kit is an educational and reasoning aid. It is **not** a simulator, a
PCB/EMI/thermal sign-off tool, or a substitute for data-sheet verification,
breadboarding, measurement, or a qualified design review. Several warnings use
deliberate heuristics (a 5% loading/current threshold and a 0.25 W resistor
power threshold); the results say so and the real component ratings must still
be checked.

## Using the calculators from Python

The calculators are plain Python functions with no MCP dependency:

```python
from ee_kit_mcp.calculators import calculate_rc_filter

result = calculate_rc_filter(
    resistance_ohm=1000.0,
    capacitance_f=1e-6,
    test_frequency_hz=159.155,
)
print(result.cutoff_hz)  # 159.1549...
print(result.gain_db)  # -3.01...
print(result.assumptions)
```

This is convenient for notebooks and for the project's own tests. The MCP server
in `ee_kit_mcp.server` is the intended agent-facing interface.

## Development

```powershell
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv build
```

The test suite covers the calculator formulas, validation failures, in-memory MCP
tool/resource calls, structured results, model-visible tool errors, and a real
stdio subprocess launch via `python -m ee_kit_mcp`. GitHub Actions runs the same
checks on Ubuntu and Windows with Python 3.11 and 3.14.

```text
src/ee_kit_mcp/
  calculators.py   pure calculations and validation
  models.py        Pydantic result models
  reference.py     formula and E-series resources
  server.py        MCP tools, resources, and stdio entry point
tests/             unit and protocol tests
.github/workflows/ CI
```

## License

[MIT](LICENSE)
