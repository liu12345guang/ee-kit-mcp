import json
import sys

import anyio
import pytest
from mcp import Client, StdioServerParameters

from ee_kit_mcp.server import server

EXPECTED_TOOLS = {
    "voltage_divider",
    "rc_filter",
    "opamp_gain",
    "led_resistor",
    "adc_quantization",
    "thermal_noise",
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_in_memory_tools_are_read_only_and_callable():
    async with Client(server, raise_exceptions=True) as client:
        tools_result = await client.list_tools()
        tools = {tool.name: tool for tool in tools_result.tools}
        assert set(tools) == EXPECTED_TOOLS

        for tool in tools.values():
            assert tool.annotations is not None
            assert tool.annotations.read_only_hint is True
            assert tool.annotations.open_world_hint is False

        result = await client.call_tool(
            "voltage_divider",
            {
                "input_voltage_v": 12.0,
                "resistor_top_ohm": 10_000.0,
                "resistor_bottom_ohm": 10_000.0,
                "tolerance_percent": 1.0,
            },
        )

        assert result.is_error is False
        assert result.structured_content is not None
        assert result.structured_content["output_voltage_v"] == pytest.approx(6.0)
        assert result.structured_content["output_voltage_min_v"] == pytest.approx(5.94)
        assert result.structured_content["warnings"] == []


@pytest.mark.anyio
async def test_in_memory_resources():
    async with Client(server, raise_exceptions=True) as client:
        resources_result = await client.list_resources()
        uris = {str(resource.uri) for resource in resources_result.resources}
        assert "ee-kit://reference/formulas" in uris
        assert "ee-kit://reference/e-series" in uris

        formula_result = await client.read_resource("ee-kit://reference/formulas")
        formula_text = formula_result.contents[0].text
        assert "Vout_unloaded" in formula_text
        assert "Johnson-Nyquist" in formula_text

        series_result = await client.read_resource("ee-kit://reference/e-series")
        series_data = json.loads(series_result.contents[0].text)
        assert len(series_data["series"]["E96"]) == 96


@pytest.mark.anyio
async def test_tool_error_is_model_visible():
    async with Client(server, raise_exceptions=True) as client:
        result = await client.call_tool(
            "rc_filter",
            {"resistance_ohm": 1000.0},
        )

        assert result.is_error is True
        assert result.structured_content is None
        assert "exactly two" in result.content[0].text


@pytest.mark.anyio
async def test_stdio_server_starts_and_completes_a_call():
    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "ee_kit_mcp"],
    )

    with anyio.fail_after(30):
        async with Client(parameters, raise_exceptions=True) as client:
            tools_result = await client.list_tools()
            assert {tool.name for tool in tools_result.tools} == EXPECTED_TOOLS

            result = await client.call_tool(
                "adc_quantization",
                {"bits": 8, "full_scale_voltage_v": 5.0},
            )
            assert result.is_error is False
            assert result.structured_content is not None
            assert result.structured_content["max_code"] == 255
