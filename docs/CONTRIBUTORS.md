# 贡献者贡献记录（Contributors）

- 生成时间：2026-12-17 21:20:00 +0800
- 生成方式：基于本仓库本地 git 历史自动统计（`git shortlog -sne`、`git log --numstat`）
- 仓库：<https://github.com/WangLX222/dct-watermark-defense>
- 统计范围：`main` 分支截至生成时的全部提交（本地提交；本轮尚未 push 到远端）

## 1. git shortlog -sne 原始输出

```text
     5	WangLX222 <WangLX222@users.noreply.github.com>
```

## 2. 贡献者总览

| 贡献者（Git 作者） | 提交数 | 新增行 | 删除行 | 累计涉及文件数 | 主要贡献 |
|---|---:|---:|---:|---:|---|
| WangLX222 | 5 | 5765 | 280 | 56 | 仓库初始化、核心算法与 dctwm 工具包设计实现、测试/文档/打包与申报材料 |

> 说明：仓库目前仅有 1 位署名贡献者（Git 作者 `WangLX222`，对应 GitHub 账号 <https://github.com/WangLX222>），全部提交均由其完成；开发过程中使用了 AI 辅助编程（详见申报书与 README），AI 工具不作为 git 署名贡献者。

## 3. 提交历史明细

| 序号 | 提交 | 日期 | 作者 | 说明 | 变更文件数 | 新增行 | 删除行 |
|---:|---|---|---|---|---:|---:|---:|
| 1 | `a76029a` | 2026-12-17 | WangLX222 | Initial commit: DCT spread-spectrum watermark defense/detect (A10/D10) with local evaluation | 12 | 589 | 0 |
| 2 | `89f6f65` | 2026-12-17 | WangLX222 | Add dctwm toolkit: CLI, API, benchmark, batch tools, tests, packaging and CI | 31 | 4356 | 198 |
| 3 | `92680ae` | 2026-12-17 | WangLX222 | Document algorithm, code-size report, security audit and CLI demo | 5 | 650 | 55 |
| 4 | `9d9efd3` | 2026-12-17 | WangLX222 | Add contributor record and code/terminal evidence screenshots | 11 | 124 | 0 |
| 5 | `436361c` | 2026-12-17 | WangLX222 | Add TYPE_CHECKING declarations for injected backend symbols in blank.py | 7 | 46 | 27 |

### 各提交涉及文件

**`a76029a` — Initial commit: DCT spread-spectrum watermark defense/detect (A10/D10) with local evaluation**

- `.gitignore`（+18 / -0）
- `LICENSE`（+21 / -0）
- `README.md`（+92 / -0）
- `backend/code/data/training.npz`（+0 / -0）
- `backend/code/dataset.py`（+16 / -0）
- `backend/code/defense-backend.py`（+94 / -0）
- `environment.yml`（+8 / -0）
- `evaluate.py`（+219 / -0）
- `judge_runtime.py`（+11 / -0）
- `requirements.txt`（+8 / -0）
- `submission/blank.py`（+86 / -0）
- `平台本地实验说明.txt`（+16 / -0）

**`89f6f65` — Add dctwm toolkit: CLI, API, benchmark, batch tools, tests, packaging and CI**

- `.github/workflows/ci.yml`（+29 / -0）
- `.gitignore`（+5 / -2）
- `dctwm/__init__.py`（+41 / -0）
- `dctwm/__main__.py`（+7 / -0）
- `dctwm/_version.py`（+4 / -0）
- `dctwm/api.py`（+38 / -0）
- `dctwm/application.py`（+169 / -0）
- `dctwm/attacks.py`（+308 / -0）
- `dctwm/batch.py`（+104 / -0）
- `dctwm/benchmark.py`（+315 / -0）
- `dctwm/cli.py`（+338 / -0）
- `dctwm/data.py`（+164 / -0）
- `dctwm/interactive.py`（+139 / -0）
- `dctwm/metrics.py`（+249 / -0）
- `dctwm/report.py`（+98 / -0）
- `dctwm/runtime.py`（+334 / -0）
- `dctwm/visualize.py`（+255 / -0）
- `evaluate.py`（+68 / -196）
- `examples/third_party_usage.py`（+73 / -0）
- `packaging/dctwm.spec`（+47 / -0）
- `packaging/entry.py`（+7 / -0）
- `pyproject.toml`（+38 / -0）
- `tests/test_attacks.py`（+124 / -0）
- `tests/test_batch_visualize.py`（+92 / -0）
- `tests/test_benchmark.py`（+108 / -0）
- `tests/test_cli.py`（+133 / -0）
- `tests/test_engine.py`（+93 / -0）
- `tests/test_metrics.py`（+105 / -0）
- `tools/count_loc.py`（+270 / -0）
- `tools/make_screenshots.py`（+338 / -0）
- `tools/security_scan.py`（+263 / -0）

**`92680ae` — Document algorithm, code-size report, security audit and CLI demo**

- `README.md`（+140 / -55）
- `docs/ALGORITHM.md`（+251 / -0）
- `docs/CLI_DEMO.txt`（+112 / -0）
- `docs/LOC_REPORT.md`（+63 / -0）
- `docs/SECURITY_AUDIT.md`（+84 / -0）

**`9d9efd3` — Add contributor record and code/terminal evidence screenshots**

- `docs/CONTRIBUTORS.md`（+124 / -0）
- `docs/images/code_01_submission_blank_defense.png`（+0 / -0）
- `docs/images/code_02_submission_blank_detect.png`（+0 / -0）
- `docs/images/code_03_runtime_engine.png`（+0 / -0）
- `docs/images/code_04_metrics_ssim.png`（+0 / -0）
- `docs/images/code_05_attacks_jpeg_blur.png`（+0 / -0）
- `docs/images/code_06_cli_benchmark.png`（+0 / -0）
- `docs/images/shot_cli_demo.png`（+0 / -0）
- `docs/images/shot_git_contrib.png`（+0 / -0）
- `docs/images/shot_loc_report.png`（+0 / -0）
- `docs/images/shot_security_scan.png`（+0 / -0）

**`436361c` — Add TYPE_CHECKING declarations for injected backend symbols in blank.py**

- `README.md`（+2 / -2）
- `docs/LOC_REPORT.md`（+6 / -6）
- `docs/SECURITY_AUDIT.md`（+4 / -4）
- `docs/images/code_01_submission_blank_defense.png`（+0 / -0）
- `docs/images/code_02_submission_blank_detect.png`（+0 / -0）
- `submission/blank.py`（+32 / -13）
- `tools/make_screenshots.py`（+2 / -2）

## 4. 按顶层目录汇总（最新提交状态）

| 目录/分组 | 文件数 | 新增行 | 删除行 | 说明 |
|---|---:|---:|---:|---|
| `(根目录)` | 9 | 177 | 200 | 根目录文件（README、evaluate.py、pyproject.toml、LICENSE 等） |
| `.github` | 1 | 29 | 0 | GitHub Actions CI |
| `backend` | 3 | 110 | 0 | 课程题包公共框架与公开练习数据 |
| `dctwm` | 15 | 2563 | 0 | 独立开发核心工具包（15 个模块） |
| `docs` | 15 | 497 | 10 | 算法文档、代码行数报告、安全审计、截图与贡献记录 |
| `examples` | 1 | 73 | 0 | 第三方程序引用示例 |
| `packaging` | 2 | 54 | 0 | PyInstaller 打包配置 |
| `submission` | 1 | 32 | 13 | 课程提交实现 defense/detect |
| `tests` | 6 | 655 | 0 | 单元测试（62 个用例） |
| `tools` | 3 | 535 | 2 | 代码行数统计、安全扫描、证据截图工具 |

## 5. git log --shortstat 原始输出

```text
a76029a 2026-12-17 WangLX222 Initial commit: DCT spread-spectrum watermark defense/detect (A10/D10) with local evaluation

 12 files changed, 589 insertions(+)
89f6f65 2026-12-17 WangLX222 Add dctwm toolkit: CLI, API, benchmark, batch tools, tests, packaging and CI

 31 files changed, 4356 insertions(+), 198 deletions(-)
92680ae 2026-12-17 WangLX222 Document algorithm, code-size report, security audit and CLI demo

 5 files changed, 650 insertions(+), 55 deletions(-)
9d9efd3 2026-12-17 WangLX222 Add contributor record and code/terminal evidence screenshots

 11 files changed, 124 insertions(+)
436361c 2026-12-17 WangLX222 Add TYPE_CHECKING declarations for injected backend symbols in blank.py

 7 files changed, 46 insertions(+), 27 deletions(-)
```

## 6. 贡献说明

1. **算法与提交实现**：`submission/blank.py` 中 `defense` / `detect` 的 DCT 中频扩频、局部能量自适应、辅助频带与聚合 Z 统计量检测均由贡献者独立设计实现（课程题包仅提供 I/O 适配框架）。
2. **工程化工具包 `dctwm`**：贡献者设计并实现了引擎封装、指标、攻击模拟、基准评测、批量处理、可视化、报告导出、CLI、交互菜单与端到端应用案例，共 15 个模块（有效代码约 1922 行）。
3. **质量保障**：贡献者编写 62 个单元测试、静态安全扫描器（0 命中）、代码行数统计器（独立开发有效代码 2787 行，不含测试）与 PyInstaller 打包配置，并完成本地全流程实测。
4. **文档**：贡献者撰写 README、`docs/ALGORITHM.md`（含 18 篇参考文献）、`docs/LOC_REPORT.md`、`docs/SECURITY_AUDIT.md`、`docs/CLI_DEMO.txt` 与本贡献记录。

