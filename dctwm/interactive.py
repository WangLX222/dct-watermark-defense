"""交互式命令行菜单：面向不熟悉命令行的用户提供对话式操作入口。"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from .batch import batch_detect, batch_embed
from .benchmark import run_benchmark
from .data import load_image, load_training_images, save_image
from .report import format_records_table, write_benchmark_bundle
from .runtime import WatermarkEngine, WatermarkError, get_engine

MENU_TEXT = """
---------------- 请选择操作 ----------------
  1  嵌入水印（单张图片）
  2  检测水印（单张图片）
  3  批量嵌入（整个目录）
  4  批量检测（整个目录）
  5  运行基准评测（公开练习数据）
  0  退出
--------------------------------------------"""


def _ask(prompt: str, default: str, input_func: Callable[[str], str]) -> str:
    raw = input_func(f"{prompt} [{default}]: ").strip()
    return raw if raw else default


def _action_embed(engine: WatermarkEngine, input_func, output_func) -> None:
    src = _ask("原图路径", str(engine.root / "backend" / "code" / "data" / "training.npz"), input_func)
    if src.lower().endswith(".npz"):
        images = load_training_images(1, root=engine.root)
        image = images[0]
        stem = "training_000"
        output_func("已从公开练习数据载入第 1 张图像。")
    else:
        image = load_image(src)
        stem = Path(src).stem
    res = engine.embed_with_quality(image)
    default_out = engine.root / "outputs" / "interactive" / f"{stem}_wm.png"
    out = Path(_ask("输出路径", str(default_out), input_func))
    save_image(out, res.embedded)
    prob = engine.detect(res.embedded)
    output_func(f"已嵌入并保存: {out}")
    output_func(
        f"PSNR = {res.psnr:.2f} dB, SSIM = {res.ssim:.4f}, "
        f"改动像素 = {res.changed_pixels}, 嵌入后检测概率 = {prob:.4f}"
    )


def _action_detect(engine: WatermarkEngine, input_func, output_func) -> None:
    src = _ask("待检测图片路径", str(engine.root / "backend" / "code" / "data" / "training.npz"), input_func)
    if src.lower().endswith(".npz"):
        image = load_training_images(1, root=engine.root)[0]
        output_func("已从公开练习数据载入第 1 张图像。")
    else:
        image = load_image(src)
    prob = engine.detect(image)
    output_func(f"watermark_probability = {prob:.6f}（越接近 1 越可能是含水印图像）")


def _action_batch_embed(engine: WatermarkEngine, input_func, output_func) -> None:
    src = _ask("输入目录", str(engine.root / "backend" / "code" / "data"), input_func)
    dst = _ask("输出目录", str(engine.root / "outputs" / "batch_embedded"), input_func)
    suffix = _ask("输出文件名后缀", "_wm", input_func)
    records = batch_embed(
        src, dst, suffix=suffix, recursive=False, engine=engine,
        progress=lambda i, n, name: output_func(f"  [{i}/{n}] {name}"),
    )
    table = format_records_table(
        records, [("input", "输入"), ("output", "输出"), ("psnr", "PSNR(dB)"), ("ssim", "SSIM")], max_rows=10
    )
    output_func(table)
    output_func(f"共嵌入 {len(records)} 张，输出目录: {dst}")


def _action_batch_detect(engine: WatermarkEngine, input_func, output_func) -> None:
    src = _ask("待检测目录", str(engine.root / "outputs" / "batch_embedded"), input_func)
    raw_thr = _ask("判定阈值（输入 none 表示只输出概率）", "0.5", input_func)
    threshold = None if raw_thr.lower() in {"none", "no", "无"} else float(raw_thr)
    records = batch_detect(src, recursive=False, threshold=threshold, engine=engine)
    columns = [("name", "文件"), ("watermark_probability", "水印概率")]
    if threshold is not None:
        columns.append(("above_threshold", "是否≥阈值"))
    output_func(format_records_table(records, columns, max_rows=10))
    output_func(f"共检测 {len(records)} 张。")


def _action_benchmark(engine: WatermarkEngine, input_func, output_func) -> None:
    raw_n = _ask("评测图像数量（1-48）", "8", input_func)
    n = max(1, min(48, int(raw_n)))
    prefix = _ask("结果输出前缀", str(engine.root / "outputs" / "interactive_benchmark"), input_func)
    images = load_training_images(n, root=engine.root)
    report = run_benchmark(
        images, engine=engine,
        progress=lambda stage, done, total: output_func(f"  进度 [{stage}] {done}/{total}"),
    )
    bundle = write_benchmark_bundle(report, prefix)
    output_func(report.to_markdown())
    output_func(f"结果已写入: {bundle.json} / {bundle.markdown} / {bundle.csv}")


def run_interactive(
    engine: WatermarkEngine | None = None,
    *,
    input_func: Callable[[str], str] = input,
    output_func: Callable[[str], None] = print,
) -> int:
    """启动交互式菜单循环；输入 0 或 EOF 退出。"""
    eng = engine or get_engine()
    output_func("dctwm 交互模式 —— DCT 中频扩频零比特水印工具（嵌入 / 检测 / 批量 / 评测）")
    actions = {
        "1": _action_embed,
        "2": _action_detect,
        "3": _action_batch_embed,
        "4": _action_batch_detect,
        "5": _action_benchmark,
    }
    while True:
        output_func(MENU_TEXT)
        try:
            choice = input_func("请输入编号: ").strip()
        except (EOFError, KeyboardInterrupt):
            output_func("\n已退出。")
            return 0
        if choice.lower() in {"0", "q", "quit", "exit"}:
            output_func("已退出。")
            return 0
        action = actions.get(choice)
        if action is None:
            output_func("无效编号，请输入 0-5。")
            continue
        try:
            action(eng, input_func, output_func)
        except (WatermarkError, OSError, ValueError, TypeError) as exc:
            output_func(f"操作失败: {exc}")


__all__ = ["run_interactive", "MENU_TEXT"]