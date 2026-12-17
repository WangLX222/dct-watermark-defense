#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""evaluate.py —— 本地自测脚本：验证 defense / detect 在公开练习数据上的有效性。

流程（与评测端合成方式一致）：
  1. 用 judge_runtime.synthesize_role_module 把 submission/blank.py 与
     backend/code/defense-backend.py 合成为可调用模块；
  2. 对 backend/code/data/training.npz 中的每张图执行 defense（嵌入水印），
     计算嵌入前后 PSNR / SSIM；
  3. 用 detect 分别对「原始图（负样本）」与「嵌入图（正样本）」打分，
     计算 ROC-AUC；
  4. 可选鲁棒性测试：JPEG 压缩、等比缩放、高斯模糊后再检测；
  5. 对照组：null_embed / null_detect（期望 AUC ≈ 0.5）。

用法（在仓库根目录）：
    python evaluate.py                 # 默认 48 张，含鲁棒性测试
    python evaluate.py --n 16 --no-robust
    python evaluate.py --save-samples  # 另存 3 组对比图到 outputs/
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend" / "code"
SUBMISSION = ROOT / "submission" / "blank.py"
DATA_DIR = BACKEND_DIR / "data"
OUTPUT_DIR = ROOT / "outputs"

for p in (str(ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import judge_runtime  # noqa: E402


# --------------------------------------------------------------------------- #
# 工具函数
# --------------------------------------------------------------------------- #
def psnr(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    mse = float(np.mean((a - b) ** 2))
    return float("inf") if mse == 0 else 10.0 * np.log10(255.0 ** 2 / mse)


def ssim(a: np.ndarray, b: np.ndarray) -> float:
    """简易全局 SSIM（亮度通道，无窗口），足以反映结构保持程度。"""
    x = np.asarray(a, dtype=np.float64).mean(axis=-1)
    y = np.asarray(b, dtype=np.float64).mean(axis=-1)
    mx, my = x.mean(), y.mean()
    vx, vy = x.var(), y.var()
    cxy = ((x - mx) * (y - my)).mean()
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return float(((2 * mx * my + c1) * (2 * cxy + c2)) / ((mx ** 2 + my ** 2 + c1) * (vx + vy + c2)))


def roc_auc(pos: np.ndarray, neg: np.ndarray) -> float:
    """Mann-Whitney U 统计量实现的 ROC-AUC（不依赖 sklearn）。"""
    pos = np.asarray(pos, dtype=np.float64)
    neg = np.asarray(neg, dtype=np.float64)
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    scores = np.concatenate([pos, neg])
    ranks = np.empty(len(scores), dtype=np.float64)
    order = np.argsort(scores, kind="mergesort")
    sorted_scores = scores[order]
    i = 0
    while i < len(scores):  # 并列分数取平均秩
        j = i
        while j + 1 < len(scores) and sorted_scores[j + 1] == sorted_scores[i]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


# --------------------------------------------------------------------------- #
# 鲁棒性攻击（仅依赖 Pillow / scipy）
# --------------------------------------------------------------------------- #
def attack_jpeg(img: np.ndarray, quality: int = 50) -> np.ndarray:
    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(np.asarray(img, dtype=np.uint8)).save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    return np.asarray(Image.open(buf).convert("RGB"), dtype=np.uint8)


def attack_resize(img: np.ndarray, factor: float = 0.9) -> np.ndarray:
    from PIL import Image

    h, w = img.shape[:2]
    pil = Image.fromarray(np.asarray(img, dtype=np.uint8))
    pil = pil.resize((max(8, int(round(w * factor))), max(8, int(round(h * factor)))), Image.BILINEAR)
    return np.asarray(pil, dtype=np.uint8)


def attack_blur(img: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    from scipy.ndimage import gaussian_filter

    return np.clip(gaussian_filter(np.asarray(img, dtype=np.float32), sigma=(sigma, sigma, 0)), 0, 255).astype(np.uint8)


def attack_noise(img: np.ndarray, sigma: float = 5.0, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    noisy = np.asarray(img, dtype=np.float32) + rng.normal(0, sigma, img.shape).astype(np.float32)
    return np.clip(noisy, 0, 255).astype(np.uint8)


ATTACKS = {
    "无攻击(clean)": lambda im: im,
    "JPEG q=50": lambda im: attack_jpeg(im, 50),
    "缩放 0.9x": lambda im: attack_resize(im, 0.9),
    "高斯模糊 σ=1.0": lambda im: attack_blur(im, 1.0),
    "高斯噪声 σ=5": lambda im: attack_noise(im, 5.0),
}


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def synth_module():
    blank = judge_runtime.read_text(SUBMISSION)
    backend = judge_runtime.read_text(BACKEND_DIR / "defense-backend.py")
    return judge_runtime.synthesize_role_module("defense", blank, backend)


def run(mod, images: np.ndarray, robust: bool, save_samples: bool) -> dict:
    embed = mod.defense
    detect = mod.detect

    originals, embedded = [], []
    psnrs, ssims = [], []
    for img in images:
        out = np.asarray(embed({"image": np.asarray(img)})["image"], dtype=np.uint8)
        originals.append(np.asarray(img, dtype=np.uint8))
        embedded.append(out)
        psnrs.append(psnr(img, out))
        ssims.append(ssim(img, out))

    rows = []
    names = list(ATTACKS) if robust else list(ATTACKS)[:1]
    for name in names:
        fn = ATTACKS[name]
        pos = np.array([detect({"image": fn(e)})["watermark_probability"] for e in embedded])
        neg = np.array([detect({"image": fn(o)})["watermark_probability"] for o in originals])
        thr = 0.5
        rows.append({
            "condition": name,
            "auc": roc_auc(pos, neg),
            "pos_mean": float(pos.mean()), "neg_mean": float(neg.mean()),
            "tpr@0.5": float((pos >= thr).mean()), "fpr@0.5": float((neg >= thr).mean()),
        })

    # 对照组：不嵌入、恒输出 0.5
    neg_null = np.array([mod.null_detect({"image": o})["watermark_probability"] for o in originals])
    null_auc = roc_auc(neg_null, neg_null)

    report = {
        "n_images": int(len(images)),
        "psnr_mean": float(np.mean(psnrs)), "psnr_min": float(np.min(psnrs)),
        "ssim_mean": float(np.mean(ssims)), "ssim_min": float(np.min(ssims)),
        "rows": rows,
        "null_auc": null_auc,
    }

    if save_samples:
        from PIL import Image

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        for i in range(min(3, len(images))):
            o, e = originals[i], embedded[i]
            diff = np.clip(np.abs(o.astype(np.int16) - e.astype(np.int16)).astype(np.float32) * 8, 0, 255).astype(np.uint8)
            panel = np.concatenate([o, e, diff], axis=1)
            Image.fromarray(panel).save(OUTPUT_DIR / f"sample_{i:02d}_orig_embedded_x8diff.png")
        print(f"示例图已保存到 {OUTPUT_DIR}")
    return report


def print_report(rep: dict) -> None:
    print(f"\n图像数: {rep['n_images']}   PSNR 均值/最小: {rep['psnr_mean']:.2f} / {rep['psnr_min']:.2f} dB"
          f"   SSIM 均值/最小: {rep['ssim_mean']:.4f} / {rep['ssim_min']:.4f}")
    print(f"{'条件':<18}{'AUC':>8}{'正样本均值':>12}{'负样本均值':>12}{'TPR@0.5':>10}{'FPR@0.5':>10}")
    for r in rep["rows"]:
        print(f"{r['condition']:<18}{r['auc']:>8.4f}{r['pos_mean']:>12.4f}{r['neg_mean']:>12.4f}"
              f"{r['tpr@0.5']:>10.3f}{r['fpr@0.5']:>10.3f}")
    print(f"{'对照组(null)':<18}{rep['null_auc']:>8.4f}   （期望 ≈ 0.5，验证评测流水线无泄漏）")


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="本地自测：DCT 扩频水印 defense / detect")
    ap.add_argument("--n", type=int, default=48, help="使用前 n 张练习图")
    ap.add_argument("--no-robust", action="store_true", help="跳过 JPEG/缩放/模糊/噪声测试")
    ap.add_argument("--save-samples", action="store_true", help="保存对比示例图到 outputs/")
    args = ap.parse_args(argv)

    import dataset  # backend/code/dataset.py

    data = dataset.load_benchmark(cache_dir=str(DATA_DIR), n=max(1, args.n))
    images = data["images"]
    print(f"已加载 {len(images)} 张练习图，尺寸 {images.shape[1]}x{images.shape[2]}；"
          f"合成模块: submission/blank.py + backend/code/defense-backend.py")

    mod = synth_module()
    rep = run(mod, images, robust=not args.no_robust, save_samples=args.save_samples)
    print_report(rep)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
