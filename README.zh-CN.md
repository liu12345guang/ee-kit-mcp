# EE-Kit MCP

**面向 AI Agent 的确定性、带假设与警告的电子学计算器。**

[English](README.md) | [简体中文](README.zh-CN.md)

[![CI](https://github.com/liu12345guang/ee-kit-mcp/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/liu12345guang/ee-kit-mcp/actions/workflows/ci.yml)

EE-Kit 是一个本地 [Model Context Protocol](https://modelcontextprotocol.io/)
（MCP）服务器，为 LLM 客户端提供六个聚焦的电子学计算工具。Agent 不再靠心算
电阻、单位换算和标准值，而是调用只读工具，得到**类型化数值，以及背后的公式、
假设和警告**。

## 为什么做这个项目

LLM Agent 适合选择方案和解释电路，但容易在单位换算、并联电阻、标准电阻值和
隐含假设上出错。只返回数字的计算器能修正算术，却掩盖了模型何时不再适用。
EE-Kit 同时处理另一半：

- **确定性计算**：用 Python 做数值运算，不靠心算。
- **结构化输出**：包括公式、假设和机器可读的警告代码。
- **只读工具**（`readOnlyHint: true`、`openWorldHint: false`）；当前服务器不写
  文件、不访问网络，也不依赖外部服务。
- **范围小而可审查**：六个聚焦的基础计算，容易测试，也容易向别人解释。
- **真正的 MCP 接口**：stdio 传输、带类型的 JSON Schema 输入、结构化结果、两个
  参考资源，以及覆盖内存调用和子进程启动的测试。

## 工具

所有输入输出默认使用 SI 基本单位，字段名会标明例外（`_ma` 是毫安，`_mhz` 是
兆赫兹）。每个工具结果都包含 `formula`、`assumptions` 和 `warnings`。

| 工具 | 计算内容 | 主要行为 |
| --- | --- | --- |
| `voltage_divider` | 带负载或不带负载的两电阻分压、容差范围、电流、电阻功率 | 可选电阻性负载；负载使输出变化超过 5% 时发出警告 |
| `rc_filter` | 一阶 RC 截止频率、时间常数、可选幅频/相频 | `resistance_ohm`、`capacitance_f`、`cutoff_hz` 三者必须且只能给两个；支持低通/高通 |
| `opamp_gain` | 反相/同相增益、dB 增益、噪声增益、可选带宽和输出 | 可选单极点 GBW 估算；输出超出电源轨时警告 |
| `led_resistor` | 串联 LED 限流电阻和实际电流 | 可使用固定电阻，或自动选择下一个更高的 E6/E12/E24/E96 值；对过流、超过 5% 电流偏差、超过 0.25 W 功耗发出警告 |
| `adc_quantization` | LSB、理想量化噪声 RMS、满幅正弦 SNR、可选编码转换 | 理想单极性饱和 ADC；输入越界时警告 |
| `thermal_noise` | 电阻电压噪声密度、可选 RMS 噪声和可用噪声功率 | 均匀温度下的 Johnson-Nyquist 模型，带宽为理想砖墙带宽 |

结果模型是普通 Pydantic 模型，因此客户端既能得到可读的 JSON 文本，也能得到带
Schema 的 `structuredContent`。

### 资源

| URI | 内容 |
| --- | --- |
| `ee-kit://reference/formulas` | 六个工具的单位约定、公式和模型边界 |
| `ee-kit://reference/e-series` | E6、E12、E24、E96 在一个十倍频程内的优先值 |

## 快速开始

环境要求：Python 3.11 或更高版本，以及 [uv](https://docs.astral.sh/uv/)。

```powershell
git clone https://github.com/liu12345guang/ee-kit-mcp.git
cd ee-kit-mcp
uv sync
uv run ee-kit-mcp
```

`uv run ee-kit-mcp` 通过 stdio 启动服务器。它会安静等待客户端先发消息，所以终端
看似空白通常表示运行正常。按 `Ctrl+C` 停止。本项目目前还没有发布到 PyPI，上述
命令使用仓库中的代码。

### 接入 MCP 客户端

配置里的路径要用**绝对路径**。通用配置示例：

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

Windows 下推荐使用正斜杠：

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

Claude Desktop 和 Cursor 使用上面的 `mcpServers` 结构；VS Code 使用 `servers`
对象，并在条目里加上 `"type": "stdio"`。很多启动失败都源于相对路径：客户端是
从自己的工作目录启动服务器的。修改配置后要完全退出并重新启动客户端。

### 示例

调用 `voltage_divider`，输入 12 V、上下电阻各 10 kΩ、容差 1%、不带负载，会得到：

```json
{
  "output_voltage_v": 6.0,
  "output_voltage_min_v": 5.94,
  "output_voltage_max_v": 6.06,
  "divider_current_ma": 0.6,
  "warnings": []
}
```

实际结果还包含 `formula`、`assumptions`、功率和其他类型化字段。

## 公式与模型边界

### 分压器

```text
Vout = Vin * Rb_eff / (Rt + Rb_eff)
Rb_eff = Rb                 (无负载)
Rb_eff = Rb || RL           (电阻性负载)
Vout_min/max = Rt 和 Rb 各自按电阻容差变化时的输出极值
```

容差计算把两个分压电阻独立变化，并把负载视为精确值；不包含温度、老化、电压系数
和自热效应。

### 一阶 RC 滤波器

```text
fc = 1 / (2 * pi * R * C)
tau = R * C
```

在 `resistance_ohm`、`capacitance_f`、`cutoff_hz` 中必须且只能提供两个，第三个
由工具求出。提供测试频率时，会返回无负载一阶网络的理想幅值、dB 增益和相位；
不包含信号源阻抗、负载阻抗和寄生参数。

### 运放增益

```text
反相：   Av = -R2 / R1
同相：   Av = 1 + R2 / R1
噪声增益：Ng = 1 + R2 / R1
带宽：   GBW / Ng   （单极点模型）
```

电源轨检查只判断标称输出是否超出两个电源轨，不包含输出摆幅余量、输出电流限制、
压摆率或容性负载稳定性。

### LED 限流电阻

```text
R_req = (Vs - N * Vf) / I_target
R_select = 请求的 E 系列中不小于 R_req 的最小值
I_actual = (Vs - N * Vf) / R_select
P_R = I_actual^2 * R_select
```

如果调用者提供固定电阻，就直接使用该值，而不是自动选标准值。模型假设所有 LED
相同、串联连接，且在工作点具有固定正向压降。

### ADC 量化

```text
LSB = FS / 2^N
code = clip(floor(Vin / LSB), 0, 2^N - 1)
noise_rms = LSB / sqrt(12)
SNR_ideal = 6.02 * N + 1.76 dB
```

这是理想单极性转换器。不包含 DNL、INL、基准噪声、时钟抖动和输入驱动噪声；
`SNR_ideal` 是满幅正弦公式值，不是数据手册中的实测动态范围。

### Johnson-Nyquist 噪声

```text
e_n = sqrt(4 * k * T * R)
Vrms = e_n * sqrt(B)
P_available = k * T * B
k = 1.380649e-23 J/K
```

电阻处于均匀绝对温度，不包含 1/f 过剩噪声和放大器噪声。

### 本项目不做什么

EE-Kit 是教学与推理辅助工具，**不是**仿真器、PCB/EMI/热签核工具，也不能替代
数据手册核对、面包板实验、测量或有资质的工程设计评审。若干警告阈值是刻意采用
的工程启发值（5% 负载/电流偏差、0.25 W 电阻功率）；结果中会说明这一点，实际
器件的额定值仍需自行核对。

## 在 Python 中直接使用

计算函数是纯 Python 函数，不依赖 MCP：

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

在 Notebook 和项目测试中使用很方便。面向 Agent 的正式接口是
`ee_kit_mcp.server` 中的 MCP 服务器。

## 开发

```powershell
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv build
```

测试覆盖计算公式、输入校验、内存 MCP 工具/资源调用、结构化结果、模型可见的
工具错误，以及通过 `python -m ee_kit_mcp` 启动真实 stdio 子进程。GitHub Actions
在 Ubuntu 和 Windows 上使用 Python 3.11 与 3.14 运行同样的检查。

```text
src/ee_kit_mcp/
  calculators.py   纯计算与校验
  models.py        Pydantic 结果模型
  reference.py     公式与 E 系列资源
  server.py        MCP 工具、资源与 stdio 入口
tests/             单元测试与协议测试
.github/workflows/ CI
```

## 许可证

[MIT](LICENSE)
