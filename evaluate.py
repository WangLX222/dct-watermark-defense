#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""evaluate.py —— 本地自测入口（基于 dctwm 工具包的轻量封装）。

功能：
  1. 载入公开练习数据 ``backend/code/data/training.npz``；
  2. 用 ``dctwm`` 合成「提交实现 + 课程后端」，对每张练习图嵌入水印并统计
     PSNR / SSIM；
  3. 在干净信道与 4 种常见攻击（JPEG q=50、缩放 0.9×、高斯模糊 σ=1.0、
     高斯噪声 σ=5）下计算正/负样本检测分数的 ROC-AUC；
  4. 输出 ``null_detect`` 对照组 AUC（期望 ≈ 0.5，验证评测流水线无泄漏）。

用法（仓库根目录）::

    python evaluate.py                        # 48 张图，含鲁棒性测试
    python evaluate.py --n 16 --no-robust     # 仅干净信道
    python evaluate.py --save-samples         # 另存 3 组对比图到 outputs/
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import dctwm  # noqa: E402
from dctwm.attacks import parse_attack_spec  # noqa: E402
from dctwm.benchmark import run_benchmark  # noqa: E402
from dctwm.data import load_training_dataset  # noqa: E402
from dctwm.metrics import roc_auc  # noqa: E402
from dctwm.visualize import save_comparison  # noqa: E402

DEFAULT_ATTACKS = [
    "identity",
    "jpeg:quality=50",
    "resize:scale=0.9",
    "gaussian_blur:sigma=1.0",
    "gaussian_noise:sigma=5.0",
]


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="本地自测：DCT 扩频水印 defense / detect")
    ap.add_argument("--n", type=int, default=48, help="使用前 n 张练习图")
    ap.add_argument("--no-robust", action="store_true", help="跳过 JPEG/缩放/模糊/噪声测试")
    ap.add_argument("--save-samples", action="store_true", help="保存对比示例图到 outputs/")
    args = ap.parse_args(argv)

    engine = dctwm.get_engine()
    images = load_training_dataset(n=max(1, args.n), root=engine.root)["images"]
    specs = [parse_attack_spec(s) for s in (DEFAULT_ATTACKS[:1] if args.no_robust else DEFAULT_ATTACKS)]
    print(
        f"已加载 {len(images)} 张练习图，尺寸 {images.shape[1]}x{images.shape[2]}；"
        f"合成模块: submission/blank.py + backend/code/defense-backend.py"
    )

    report = run_benchmark(images, engine=engine, attacks=specs)
    psnr_min = "inf" if not np.isfinite(report.psnr_min) else f"{report.psnr_min:.2f}"
    print(
        f"\n图像数: {report.n_images}   PSNR 均值/最小: {report.psnr_mean:.2f} / {psnr_min} dB"
        f"   SSIM 均值/最小: {report.ssim_mean:.4f} / {report.ssim_min:.4f}"
    )
    print(f"{'条件':<22}{'AUC':>8}{'TPR@FPR≤5%':>12}{'正样本均值':>12}{'负样本均值':>12}{'准确率':>10}")
    for c in report.conditions:
        print(
            f"{c.label:<22}{c.auc:>8.4f}{c.tpr_at_fpr5:>12.3f}{c.pos_mean:>12.4f}"
            f"{c.neg_mean:>12.4f}{c.accuracy:>10.3f}"
        )

    # 对照组：不嵌入、恒输出 0.5，验证评测流水线无泄漏
    null_scores = np.array([engine.null_detect(img) for img in images[: min(8, len(images))]])
    print(f"{'对照组(null)':<22}{roc_auc(null_scores, null_scores):>8.4f}   （期望 ≈ 0.5，验证评测流水线无泄漏）")

    if args.save_samples:
        out_dir = engine.root / "outputs"
        for i in range(min(3, len(images))):
            res = engine.embed_with_quality(images[i])
            save_comparison(out_dir / f"sample_{i:02d}_orig_embedded_x10diff.png", images[i], res.embedded)
        print(f"示例对比图已保存到 {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())