# 代码行数统计报告

- 统计时间：2026-12-17T21:19:09+08:00
- 统计工具：`tools/count_loc.py`（基于 `ast` + `tokenize`，可复现）
- 统计口径：仅统计本项目独立编写的代码；课程题包提供的后端框架与运行时（见文末）不计入。
- 有效代码行 = 含真实语法/逻辑 token 的行（剔除空行、纯注释行与文档字符串行）。

## 1. 分组汇总

| 文件组 | 文件数 | 总行数 | 空行 | 注释行 | 文档字符串行 | 有效代码行 |
|---|---:|---:|---:|---:|---:|---:|
| 核心库 dctwm/ | 15 | 2563 | 391 | 58 | 201 | 1922 |
| 评测入口与提交实现 | 2 | 196 | 38 | 14 | 18 | 126 |
| 开发工具 tools/ | 3 | 871 | 106 | 20 | 42 | 703 |
| 测试 tests/ | 6 | 655 | 105 | 0 | 6 | 544 |
| 示例 examples/ | 1 | 73 | 14 | 3 | 10 | 46 |
| **独立开发合计** | **27** | **4358** | **654** | **95** | **277** | **3341** |

其中：

- 功能源码（`dctwm/` + `evaluate.py` + `submission/blank.py` + `tools/` + `examples/`，不含测试）：**21 个文件、有效代码 2797 行**；
- 其中仅 `dctwm/` 库与 `submission/blank.py` 算法实现：17 个文件、有效代码 2048 行；
- 单元测试（`tests/`）：6 个文件、有效代码 544 行。

## 2. 文件明细

| 文件 | 总行数 | 空行 | 注释行 | 文档字符串行 | 有效代码行 |
|---|---:|---:|---:|---:|---:|
| `dctwm/__init__.py` | 41 | 5 | 0 | 15 | 24 |
| `dctwm/__main__.py` | 7 | 2 | 0 | 1 | 4 |
| `dctwm/_version.py` | 4 | 1 | 0 | 1 | 2 |
| `dctwm/api.py` | 38 | 15 | 0 | 12 | 13 |
| `dctwm/application.py` | 169 | 17 | 3 | 10 | 139 |
| `dctwm/attacks.py` | 308 | 56 | 9 | 22 | 221 |
| `dctwm/batch.py` | 104 | 12 | 0 | 19 | 76 |
| `dctwm/benchmark.py` | 315 | 35 | 6 | 15 | 259 |
| `dctwm/cli.py` | 338 | 54 | 8 | 14 | 262 |
| `dctwm/data.py` | 164 | 29 | 0 | 13 | 123 |
| `dctwm/interactive.py` | 139 | 19 | 0 | 2 | 118 |
| `dctwm/metrics.py` | 249 | 40 | 5 | 24 | 180 |
| `dctwm/report.py` | 98 | 16 | 0 | 5 | 77 |
| `dctwm/runtime.py` | 334 | 48 | 17 | 34 | 235 |
| `dctwm/visualize.py` | 255 | 42 | 10 | 14 | 189 |
| `evaluate.py` | 91 | 16 | 0 | 16 | 59 |
| `submission/blank.py` | 105 | 22 | 14 | 2 | 67 |
| `tools/count_loc.py` | 270 | 29 | 2 | 16 | 223 |
| `tools/make_screenshots.py` | 338 | 45 | 17 | 16 | 260 |
| `tools/security_scan.py` | 263 | 32 | 1 | 10 | 220 |
| `tests/test_attacks.py` | 124 | 21 | 0 | 1 | 102 |
| `tests/test_batch_visualize.py` | 92 | 14 | 0 | 1 | 77 |
| `tests/test_benchmark.py` | 108 | 16 | 0 | 1 | 91 |
| `tests/test_cli.py` | 133 | 18 | 0 | 1 | 114 |
| `tests/test_engine.py` | 93 | 17 | 0 | 1 | 75 |
| `tests/test_metrics.py` | 105 | 19 | 0 | 1 | 85 |
| `examples/third_party_usage.py` | 73 | 14 | 3 | 10 | 46 |

## 3. 不计入统计的课程题包提供文件（仅作对照）

| 文件 | 总行数 | 说明 |
|---|---:|---|
| `backend/code/defense-backend.py` | 94 | 题包提供的 DCT/YCbCr/erf 公共框架 |
| `backend/code/dataset.py` | 16 | 题包提供的练习数据加载器 |
| `judge_runtime.py` | 11 | 题包提供的模块合成运行时 |
