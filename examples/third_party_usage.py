#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""第三方程序引用示例：模拟内容平台的「上传 → 嵌入 → 二次传播 → 核验」流水线。

本示例不修改 dctwm 任何代码，仅通过 ``import dctwm`` 调用公共 API，
演示第三方软件将 dctwm 作为依赖库使用的方式。

用法::

    python examples/third_party_usage.py
    python examples/third_party_usage.py --image path/to/photo.jpg --out-dir outputs/example
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import dctwm  # noqa: E402
from dctwm.attacks import jpeg_compress  # noqa: E402
from dctwm.data import load_image, load_training_images, save_image  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="第三方程序调用 dctwm 的完整示例")
    parser.add_argument("--image", help="输入图片路径；缺省使用公开练习第 1 张")
    parser.add_argument("--out-dir", default=str(ROOT / "outputs" / "example"), help="示例输出目录")
    args = parser.parse_args(argv)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. 载入待发布图片
    if args.image:
        image = load_image(args.image)
        source = args.image
    else:
        image = load_training_images(1, root=ROOT)[0]
        source = "backend/code/data/training.npz#0"
    print(f"[0] 第三方程序载入图片: {source}  尺寸 {image.shape[1]}x{image.shape[0]}")
    print(f"[1] 通过 public API 调用 dctwm {dctwm.__version__}（无需了解内部后端框架）")

    # 2. 发布前嵌入水印并做质量检查
    result = dctwm.embed_with_quality(image)
    wm_path = save_image(out_dir / "upload_watermarked.png", result.embedded)
    print(
        f"[2] 嵌入完成: PSNR={result.psnr:.2f} dB  SSIM={result.ssim:.4f}  "
        f"改动像素={result.changed_pixels} -> {wm_path.name}"
    )

    # 3. 平台审核侧：对原图与嵌入图分别检测
    p_clean = dctwm.detect(image)
    p_wm = dctwm.detect(result.embedded)
    print(f"[3] 盲检测: 原图 prob={p_clean:.4f}  嵌入图 prob={p_wm:.4f}")

    # 4. 模拟第三方社交平台二次压缩（JPEG q=60）后再次核验
    forwarded = jpeg_compress(result.embedded, quality=60)
    fp_path = save_image(out_dir / "forwarded_jpeg60.jpg", forwarded)
    p_fwd = dctwm.detect(forwarded)
    print(f"[4] 二次压缩副本({fp_path.name}) 检测 prob={p_fwd:.4f}")
    verdict = "仍保持高置信" if p_fwd >= 0.9 else "明显衰减（强压缩为当前算法边界）"
    print(f"[5] 结论: 嵌入图检测概率 {p_wm:.4f}；JPEG q=60 后 {p_fwd:.4f}，{verdict}。")
    print("    全量统计可运行 `python -m dctwm benchmark` 查看（JPEG q=50 AUC≈0.805）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())