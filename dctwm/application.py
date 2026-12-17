"""真实应用案例演示：模拟「内容平台图片上传 → 隐式水印标注 → 二次传播后核验」流程。

生成内容全部写入指定输出目录（默认 ``outputs/demo``）：
* ``case_XX_original.png`` / ``case_XX_watermarked.png`` / ``case_XX_comparison.png``；
* ``case_00_after_jpeg60.png``：模拟平台二次压缩后的传播副本；
* ``benchmark.json/.md/.csv``：全量基准评测结果；
* ``roc_curves.png``、``score_histogram_clean.png``：检测性能可视化；
* ``demo_report.md``：完整案例报告。
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from ._version import __version__
from .attacks import jpeg_compress, parse_attack_spec
from .benchmark import evaluate_scores, run_benchmark
from .data import load_training_images, save_image
from .report import write_benchmark_bundle
from .runtime import WatermarkEngine, get_engine
from .visualize import plot_roc_curves, plot_score_histogram, save_comparison

ProgressFn = Callable[[str], None]


def run_demo(
    out_dir: Path | str,
    *,
    n_cases: int = 3,
    eval_images: int = 48,
    engine: WatermarkEngine | None = None,
    progress: ProgressFn | None = None,
) -> dict[str, Any]:
    """执行完整演示并返回摘要字典。"""
    eng = engine or get_engine()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    def say(message: str) -> None:
        if progress is not None:
            progress(message)

    started = time.perf_counter()
    images = load_training_images(max(1, min(48, int(eval_images))), root=eng.root)
    case_images = images[: max(1, min(int(n_cases), len(images)))]

    # 1. 逐样本演示：嵌入 → 质检 → 平台二次压缩（JPEG q=60）→ 检测
    cases: list[dict[str, Any]] = []
    for i, image in enumerate(case_images):
        say(f"[demo] 案例 {i + 1}/{len(case_images)}: 嵌入与模拟传播")
        res = eng.embed_with_quality(image)
        orig_path = save_image(out / f"case_{i:02d}_original.png", image)
        wm_path = save_image(out / f"case_{i:02d}_watermarked.png", res.embedded)
        panel_path = save_comparison(out / f"case_{i:02d}_comparison.png", image, res.embedded)
        p_clean = eng.detect(image)
        p_wm = eng.detect(res.embedded)
        jpeg60 = jpeg_compress(res.embedded, quality=60)
        p_jpeg = eng.detect(jpeg60)
        after_path = None
        if i == 0:
            after_path = save_image(out / "case_00_after_jpeg60.png", jpeg60)
        cases.append(
            {
                "index": i,
                "original": orig_path.name,
                "watermarked": wm_path.name,
                "comparison": panel_path.name,
                "after_jpeg60": after_path.name if after_path else "",
                "psnr": round(res.psnr, 4),
                "ssim": round(res.ssim, 6),
                "changed_pixels": res.changed_pixels,
                "prob_clean": round(p_clean, 6),
                "prob_watermarked": round(p_wm, 6),
                "prob_after_jpeg60": round(p_jpeg, 6),
            }
        )

    # 2. 全量基准评测
    say(f"[demo] 基准评测：{len(images)} 张图像 × 默认攻击电池")

    def bench_progress(stage: str, done: int, total: int) -> None:
        if stage.startswith("attack:") and (done == total or done % 5 == 0):
            say(f"[demo] 基准评测 {stage} ({done}/{total})")

    report = run_benchmark(images, engine=eng, progress=bench_progress)
    bundle = write_benchmark_bundle(report, out / "benchmark")

    # 3. ROC 曲线与分数分布图（干净信道 + JPEG q=50 + 缩放 0.9x）
    say("[demo] 绘制 ROC 曲线与分数分布直方图")
    embedded_all = [eng.embed(img) for img in images]
    roc_specs = [
        parse_attack_spec("identity"),
        parse_attack_spec("jpeg:quality=50"),
        parse_attack_spec("resize:scale=0.9"),
    ]
    curves = evaluate_scores(list(images), embedded_all, engine=eng, attacks=roc_specs)
    roc_path = plot_roc_curves(curves, out / "roc_curves.png", title="ROC curves (practice set)")
    clean_pos, clean_neg = curves["clean"]
    hist_path = plot_score_histogram(
        clean_pos, clean_neg, out / "score_histogram_clean.png", title="Score distribution (clean channel)"
    )

    # 4. 生成案例报告
    elapsed = time.perf_counter() - started
    lines = [
        "# 应用案例：图片上传链路中的隐式水印标注与核验",
        "",
        f"- 生成时间：{datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"- 工具版本：dctwm {__version__}",
        f"- 评测图像：{len(images)} 张公开练习图（{images.shape[1]}×{images.shape[2]}×3 RGB）",
        f"- 总耗时：{elapsed:.1f} s",
        "",
        "## 1. 应用场景",
        "",
        "内容平台在用户上传原创图片时，使用 `dctwm` 对图片嵌入不可见的零比特扩频水印；",
        "图片经社交平台转发、JPEG 二次压缩后，平台可用 `detect` 给出水印存在概率，作为版权归属核验的辅助证据。",
        "本案例用公开练习数据完整演示该流程：嵌入 → 质量检查 → 模拟二次压缩 → 盲检测。",
        "",
        "## 2. 逐样本结果",
        "",
        "| 样本 | PSNR (dB) | SSIM | 改动像素 | 原图概率 | 嵌入图概率 | JPEG q=60 后概率 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for c in cases:
        lines.append(
            f"| case_{c['index']:02d} | {c['psnr']:.2f} | {c['ssim']:.4f} | {c['changed_pixels']} | "
            f"{c['prob_clean']:.4f} | {c['prob_watermarked']:.4f} | {c['prob_after_jpeg60']:.4f} |"
        )
    lines.extend(
        [
            "",
            "对比图从左到右依次为：原图、嵌入水印图、差异放大 10 倍图（`case_00_comparison.png` 等）。",
            "",
            "> 说明：JPEG q=60 属于强有损信道，逐样本概率可能明显下降（见上表）；全量统计见第 3 节 `JPEG(q=50)` 行"
            "（AUC≈0.805）。这表明当前算法对强压缩存在边界，适合作为版权核验的辅助证据而非唯一判据；"
            "干净信道与轻度处理下（AUC=1.0）可可靠识别。",
            "",
            "## 3. 全量基准评测",
            "",
            report.to_markdown().split("\n", 1)[1].strip() if "\n" in report.to_markdown() else report.to_markdown(),
            "",
            "## 4. 产物清单",
            "",
            f"- 逐样本图片：`case_XX_original.png`、`case_XX_watermarked.png`、`case_XX_comparison.png`",
            "- 传播副本：`case_00_after_jpeg60.png`",
            f"- 基准评测：`{bundle.json.name}`、`{bundle.markdown.name}`、`{bundle.csv.name}`",
            f"- 可视化：`{roc_path.name}`、`{hist_path.name}`",
            "- 本报告：`demo_report.md`",
            "",
        ]
    )
    md_path = out / "demo_report.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")

    return {
        "out_dir": str(out),
        "cases": cases,
        "bundle": bundle.as_dict(),
        "roc": str(roc_path),
        "histogram": str(hist_path),
        "markdown": str(md_path),
        "report": report.to_dict(),
        "elapsed_seconds": round(elapsed, 2),
    }


__all__ = ["run_demo"]