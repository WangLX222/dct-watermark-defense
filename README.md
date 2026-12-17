# dctwm —— DCT 中频扩频零比特图像水印工具

课程「人工智能安全与伦理」媒体对抗题（A10 / D10）防御方实现：在 RGB 图像亮度通道的 8×8 DCT 中频系数上嵌入零比特扩频水印，并提供对应的盲检测器。项目在满足课程提交接口的同时，封装为**可被第三方程序引用的 Python 包**、**命令行工具**、**交互式菜单**与**PyInstaller 单文件可执行程序**。

- **纯算法**，CPU 即可运行，无需训练、无网络请求；
- **嵌入端** `defense(sample)`：局部能量自适应强度 + 宿主反相干扰抑制 + 4 个同阶中频辅助频带；
- **检测端** `detect(request)`：主/辅双频带逐块归一化相关，聚合 Z 统计量后映射为 `watermark_probability ∈ [0,1]`；
- 仓库地址：<https://github.com/WangLX222/dct-watermark-defense>

> 本仓库只包含公开练习数据（`backend/code/data/training.npz`，独立准备的 48 张图），**不含**正式测试数据、隐藏标签或评测端代码。本地自测指标不代表正式评分。

## 功能一览（5 个相互独立的功能）

| # | 功能 | 入口 | 说明 |
|---|---|---|---|
| 1 | 水印嵌入 | `dctwm.embed(image)` / `dctwm embed` / `defense()` | 单张 RGB 图像嵌入，返回新图像与 PSNR/SSIM；可输出三拼对比图 |
| 2 | 盲检测 | `dctwm.detect(image)` / `dctwm detect` / `detect()` | 无需原图，输出 [0,1] 水印概率 |
| 3 | 鲁棒性基准评测 | `dctwm benchmark` / `dctwm.benchmark.run_benchmark` | 9 类攻击、10 个默认条件，导出 JSON / Markdown / CSV，含 ROC-AUC、TPR@FPR≤5% 等 |
| 4 | 目录级批量处理 | `dctwm batch-embed` / `batch-detect` / `dctwm.batch` | 批量嵌入（保留相对目录结构，可 verify）与批量检测、导出记录 |
| 5 | 可视化、应用案例与交互 | `dctwm demo` / `dctwm attack` / `dctwm interactive` | 对比面板、ROC 曲线、分数直方图、端到端案例报告、交互式菜单 |

此外：

- **第三方程序可直接引用**：`import dctwm` 公共 API、可编辑安装（`pip install -e .`）、console script `dctwm`；完整示例见 `examples/third_party_usage.py`；
- **可编译为可执行软件**：`packaging/dctwm.spec` 使用 PyInstaller 打成单文件 `dctwm.exe`，内置交互式菜单；
- **静态安全审计**：`tools/security_scan.py` 规则扫描 0 命中（`docs/SECURITY_AUDIT.md`）；
- **测试**：`tests/` 共 62 个 `unittest` 用例，全部通过；`.github/workflows/ci.yml` 提供 GitHub Actions 配置。

## 目录结构

```
.
├── submission/blank.py              # 课程提交实现：defense / detect（核心算法）
├── backend/code/                    # 课程题包公共框架、数据加载器与 48 张公开练习图
├── judge_runtime.py                 # 题包提供的模块合成运行时
├── dctwm/                           # ★ 独立开发的核心工具包（15 个模块）
│   ├── runtime.py                   #   引擎：合成、输入校验、embed/detect/embed_with_quality/info
│   ├── api.py                       #   公共函数式 API：embed / detect / embed_with_quality / info
│   ├── metrics.py                   #   MSE/PSNR/SSIM/像素改动统计/ROC-AUC/TPR@FPR/ECE
│   ├── attacks.py                   #   9 类攻击模拟（JPEG、缩放、模糊、噪声、亮度、对比度、裁剪…）
│   ├── benchmark.py                 #   基准评测与可序列化 BenchmarkReport（JSON/Markdown/CSV）
│   ├── batch.py                     #   目录级批量嵌入 / 批量检测
│   ├── visualize.py                 #   对比面板、ROC 曲线、分数直方图（Pillow 绘制）
│   ├── report.py                    #   结果包导出、记录 JSON/CSV、终端 Markdown 表格
│   ├── application.py               #   端到端应用案例（demo）
│   ├── cli.py / __main__.py         #   命令行：info/embed/detect/attack/benchmark/batch-*/demo/interactive
│   ├── interactive.py               #   交互式菜单模式
│   ├── data.py                      #   图像与公开练习数据读写、批次描述
│   └── _version.py
├── evaluate.py                      # 本地自测入口（调用 dctwm 的轻量脚本）
├── examples/third_party_usage.py    # 第三方程序引用示例（上传→嵌入→压缩→核验）
├── tools/
│   ├── count_loc.py                 # 独立开发代码行数统计（ast + tokenize）
│   ├── security_scan.py             # 静态安全扫描（后门/外联/动态执行等规则）
│   └── make_screenshots.py          # 代码与终端证据截图生成
├── tests/                           # 62 个单元测试（metrics/attacks/engine/benchmark/batch/visualize/cli）
├── docs/
│   ├── ALGORITHM.md                 # 算法原理详述 + 18 篇参考文献
│   ├── SECURITY_AUDIT.md            # 安全测试与代码审计报告（生成）
│   ├── LOC_REPORT.md                # 代码行数统计报告（生成）
│   ├── CONTRIBUTORS.md              # 贡献者贡献记录（生成）
│   ├── CLI_DEMO.txt                 # CLI 会话实录（生成）
│   └── images/                      # 代码截图 / 终端截图 / 应用案例图
├── packaging/dctwm.spec, entry.py   # PyInstaller 打包配置
├── .github/workflows/ci.yml         # GitHub Actions CI
├── pyproject.toml                   # 包元数据与 console script 定义
├── evaluate.py / requirements.txt / environment.yml
├── LICENSE（MIT） / .gitignore / 平台本地实验说明.txt
└── outputs/                         # 运行产物（git 忽略）
```

## 安装

### 1. conda 环境（与课程评测环境一致）

```bash
conda env create -f environment.yml
conda activate dct-watermark
# 或手动：conda create -n dct-watermark python=3.11 -y && conda activate dct-watermark
#         pip install -r requirements.txt

# 安装 dctwm 命令行入口（可编辑安装，不重新解析依赖）
pip install -e . --no-deps
dctwm --version
```

`requirements.txt` 中 torch 为 CPU 版（`--extra-index-url https://download.pytorch.org/whl/cpu`，用于评测端 `joblib-v1` 容器）；`dctwm` 核心功能只需要 `numpy` / `scipy` / `Pillow` / `joblib`。

### 2. 可执行程序（可选，Windows 单文件）

```powershell
pip install pyinstaller
pyinstaller packaging/dctwm.spec --noconfirm
dist\dctwm.exe info
dist\dctwm.exe interactive
```

## 快速开始

### 命令行（`dctwm` 等价于 `python -m dctwm`）

```bash
dctwm info                                             # 引擎配置、频带位置、可用攻击
dctwm embed photo.png -o outputs/photo_wm.png --panel outputs/panel.png
dctwm detect outputs/photo_wm.png                     # watermark_probability = ...
dctwm attack outputs/photo_wm.png -a jpeg:quality=50 -o outputs/photo_jpeg50.jpg
dctwm benchmark --out-prefix outputs/benchmark         # 48 图 × 默认 10 条件，导出 json/md/csv
dctwm batch-embed input_dir outputs/batch --verify     # 批量嵌入并回检
dctwm batch-detect outputs/batch --threshold 0.5       # 批量检测
dctwm demo --out-dir outputs/demo                      # 端到端应用案例（图片、ROC、报告）
dctwm interactive                                      # 交互式菜单（0-5）
```

### Python API（第三方引用）

```python
import dctwm
embedded = dctwm.embed(rgb_uint8_image)      # 嵌入水印，返回 uint8 H×W×3
prob = dctwm.detect(embedded)               # 盲检测概率 ∈ [0,1]
res = dctwm.embed_with_quality(rgb_uint8_image)   # res.embedded / res.psnr / res.ssim
```

完整可运行示例：`python examples/third_party_usage.py`（模拟平台上传 → 嵌入 → JPEG 二次压缩 → 核验）。

## 本地自测结果

在 48 张 512×512 公开练习图上的实测（`python -m dctwm benchmark` / `python evaluate.py`，CPU，约 20 s）：

- 嵌入质量：PSNR 均值 **45.95 dB**（最小 43.54 dB），SSIM 均值 **0.9885**（最小 0.9829）；
- 对照 `null_detect` AUC = **0.5000**（验证评测流水线无泄漏）。

| 攻击条件 | AUC | TPR@FPR≤5% | 正样本均值 | 负样本均值 | 最优阈值准确率 |
|---|---:|---:|---:|---:|---:|
| clean | 1.0000 | 1.000 | 1.0000 | 0.5435 | 1.000 |
| JPEG(q=90) | 1.0000 | 1.000 | 1.0000 | 0.5472 | 1.000 |
| JPEG(q=75) | 1.0000 | 1.000 | 0.9994 | 0.5014 | 1.000 |
| JPEG(q=50) | 0.8051 | 0.396 | 0.7612 | 0.5274 | 0.781 |
| resize(x0.9) | 0.7682 | 0.208 | 0.5671 | 0.4959 | 0.760 |
| blur(sigma=1.0) | 1.0000 | 1.000 | 1.0000 | 0.4477 | 1.000 |
| noise(sigma=5.0) | 1.0000 | 1.000 | 1.0000 | 0.4801 | 1.000 |
| salt_pepper(0.01) | 1.0000 | 1.000 | 1.0000 | 0.6057 | 1.000 |
| brightness(+10) | 1.0000 | 1.000 | 1.0000 | 0.5458 | 1.000 |
| center_crop(0.9) | 1.0000 | 1.000 | 0.9996 | 0.4781 | 1.000 |

> 说明：SSIM 采用 Wang 等（2004）高斯窗局部统计实现（σ=1.5，亮度通道）；正样本为嵌入水印后的图像，负样本为原图，两者施加同一攻击后由 `detect` 打分。检测概率以 0.5 为对称中心，因此以排序指标 ROC-AUC 为主。JPEG q=50 与 0.9× 缩放是当前算法的薄弱环节，详见「局限」。

## 算法要点

1. RGB → YCbCr，仅修改亮度 Y；
2. 8×8 分块正交 DCT-II；
3. 主频带 `SELECTED` 8 个中频系数 + 辅助频带 `(0,2)(2,0)(0,3)(3,0)`，避开 DC/极低频与极高频；
4. 强度按块 AC 能量自适应：`ALPHA=2.0`，主频带有效 2.3，辅助 1.5，缩放 `clip(能量比, 0.25, 2.5)`；
5. 宿主反相时额外削弱 35%（主）/ 25%（辅），提高检测翻转成功率；
6. 检测：逐块归一化相关 `c_b`，`z = 0.82·√(K₁N)·mean(c₁) + 0.18·√(K₂N)·mean(c₂)`；
7. 概率映射 `p = 0.5·(1 + erf(z / (3√2)))`，放缓饱和斜率避免 `float32` 输出饱和为 1.0。

完整的公式推导、复杂度分析、鲁棒性讨论与 **18 篇参考文献**见 [`docs/ALGORITHM.md`](docs/ALGORITHM.md)。

## 安全性与质量保障

- **静态安全审计**：`python tools/security_scan.py` 对 26 个独立开发源码文件（4095 行）扫描 10 条规则（动态执行/命令执行/网络/反序列化/混淆/原生库/删除），结果为 **PASS，0 命中**，详见 [`docs/SECURITY_AUDIT.md`](docs/SECURITY_AUDIT.md)；
- **单元测试**：`python -m unittest discover -s tests -v`，62 个用例全部通过（约 5 s）；
- **代码行数**：`python tools/count_loc.py`，独立开发有效代码 **2797 行**（不含测试；含测试合计 3341 行，27 个文件），详见 [`docs/LOC_REPORT.md`](docs/LOC_REPORT.md)；
- **许可证**：MIT（见 `LICENSE`）。第三方依赖 numpy（BSD-3）、scipy（BSD-3）、Pillow（HPND）、joblib（BSD-3）、PyTorch（BSD-3）均为宽松许可证，无 GPL 冲突；
- **贡献记录**：见 [`docs/CONTRIBUTORS.md`](docs/CONTRIBUTORS.md)；
- **真实应用案例**：`python -m dctwm demo` 生成逐样本图片、ROC 曲线、直方图与 `outputs/demo/demo_report.md`（场景、使用方式与效果见该报告）。

## 局限

- 强 JPEG 压缩（q≤50）与 0.9× 缩放下检测性能明显下降（AUC 分别约 0.805、0.768），适合作为辅助证据而非唯一判据；
- 零比特水印只判断存在性，不携带额外载荷；
- `SEED` 等参数在本题中公开，实际部署应保密或更换私有种子；
- 旋转、强裁剪、打印扫描等几何攻击未纳入默认评测电池，可通过 `dctwm.attacks` 扩展。

## 许可

MIT License（见 `LICENSE`）。公开练习数据仅用于课程学习与复现。