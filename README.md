# DCT 中频扩频零比特水印（防御方 Baseline 增强）

课程「人工智能安全与伦理」媒体对抗题（A10 / D10）防御方实现：在 RGB 图像亮度通道的 8×8 DCT 中频系数上嵌入零比特扩频水印，并提供对应的盲检测器。

- **纯算法**，CPU 即可运行，无需训练；
- 嵌入端 `defense(sample)`：按块局部能量自适应强度 + 宿主反相干扰抑制 + 4 个同阶中频辅助频带；
- 检测端 `detect(request)`：主/辅双频带逐块归一化相关，聚合为 Z 统计量后经标准正态 CDF 映射为 `watermark_probability ∈ [0,1]`。

> 本仓库只包含公开练习数据（`backend/code/data/training.npz`，独立准备的 48 张图），**不含**正式测试数据、隐藏标签或评测端代码。本地自测指标不代表正式评分。

## 目录结构

```
.
├── submission/
│   └── blank.py                 # 学生实现：defense / detect（核心代码）
├── backend/code/
│   ├── defense-backend.py       # 题包公共框架：颜色空间、DCT 分块、PN 序列、erf、null 对照
│   ├── dataset.py               # 练习数据加载器
│   └── data/training.npz        # 公开练习图（48 张）
├── judge_runtime.py             # 把 blank.py 与 backend 合成为可调用模块（评测端同款方式）
├── evaluate.py                  # 本地自测：PSNR/SSIM、ROC-AUC、鲁棒性、null 对照
├── requirements.txt
├── environment.yml              # conda 环境定义
├── outputs/                     # 自测示例图（git 忽略）
└── 平台本地实验说明.txt
```

## 环境安装（conda）

```bash
# 方式一：直接用 environment.yml
conda env create -f environment.yml
conda activate dct-watermark

# 方式二：手动创建
conda create -n dct-watermark python=3.11 -y
conda activate dct-watermark
pip install -r requirements.txt
```

`requirements.txt` 中 torch 为 CPU 版（`--extra-index-url https://download.pytorch.org/whl/cpu`），评测端以 `joblib-v1` / `torch.load(weights_only=True)` 容器加载权重；本题纯算法，实际只需要 `numpy` / `scipy` / `Pillow`，torch 与 joblib 保留以与评测环境版本一致。

## 本地运行

```bash
conda activate dct-watermark
python evaluate.py                 # 48 张图，含 JPEG / 缩放 / 模糊 / 噪声鲁棒性
python evaluate.py --n 16 --no-robust --save-samples
```

输出示例（填充自本机实测，见下文「自测结果」）：每张图的 PSNR / SSIM，以及各攻击条件下「嵌入图 vs 原图」的 ROC-AUC，并附带 `null_detect` 对照（期望 AUC ≈ 0.5）。

## 接口

```python
embedded_rgb_uint8 = defense({"image": rgb_uint8})["image"]
prob = detect({"image": rgb_uint8})["watermark_probability"]   # 0=高置信无水印, 1=高置信有水印
```

`defense` 与 `detect` 依赖 `defense-backend.py` 提供的 `_rgb_to_ycbcr`、`_dct2_blocks`、`SELECTED`、`_PN`、`ALPHA`、`_erf` 等符号，需通过 `judge_runtime.synthesize_role_module("defense", blank_src, backend_src)` 合成后调用（`evaluate.py` 已演示）。

## 算法要点

| 步骤 | 说明 |
|---|---|
| 颜色空间 | RGB → YCbCr，仅修改亮度 Y |
| 变换 | 8×8 分块 DCT-II（正交归一化） |
| 嵌入位置 | 主频带 `SELECTED` 8 个中频系数 + 辅助频带 `(0,2)(2,0)(0,3)(3,0)`，避开 DC / 极低频 |
| 强度 | `ALPHA × clip(块AC能量 / 全图平均能量, 0.25, 2.5)` |
| 反相抑制 | 原系数与 PN 反相时额外削弱 35%（主）/ 25%（辅），提高检测翻转成功率 |
| 检测 | 逐块归一化相关 `c_b`，`z = 0.82·√(K₁n)·mean(c₁) + 0.18·√(K₂n)·mean(c₂)` |
| 概率映射 | `0.5·(1 + erf(z / (3√2)))`，放缓饱和斜率避免 float32 饱和为 1.0 |

## 自测结果（本机，48 张 512×512 练习图，CPU）

| 条件 | AUC | 正样本均值 | 负样本均值 |
|---|---|---|---|
| 无攻击 | 1.0000 | 1.0000 | 0.5435 |
| JPEG q=50 | 0.8051 | 0.7612 | 0.5274 |
| 缩放 0.9x | 0.7682 | 0.5671 | 0.4959 |
| 高斯模糊 σ=1.0 | 1.0000 | 0.9999 | 0.4443 |
| 高斯噪声 σ=5 | 1.0000 | 1.0000 | 0.4934 |
| 对照 `null_detect` | 0.5000 | — | — |

嵌入质量：PSNR 均值 45.95 dB（最小 43.54 dB），SSIM 均值 0.9988（最小 0.9949）。

说明：`detect` 输出的是以 0.5 为中心的对称概率映射（z=0 时为 0.5），无水印图的均值天然在 0.5 附近，因此评测以 **ROC-AUC** 为准，而非固定 0.5 阈值的 TPR/FPR。`evaluate.py` 同时输出两者仅供参考。

## 许可

MIT License（见 `LICENSE`）。练习数据仅用于课程学习与复现。
