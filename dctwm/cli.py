"""命令行入口：``dctwm <command>`` / ``python -m dctwm <command>``。

子命令：
  info          显示引擎配置与算法参数
  embed         单张图片嵌入水印
  detect        单张图片检测水印概率
  attack        对图片施加指定攻击（便于复现鲁棒性测试）
  benchmark     在公开练习数据上运行基准评测并导出 JSON/Markdown/CSV
  batch-embed   目录级批量嵌入
  batch-detect  目录级批量检测
  demo          运行端到端真实应用案例（生成图片、图表与报告）
  interactive   交互式菜单模式
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from ._version import __version__
from .attacks import DEFAULT_BATTERY, list_attacks, parse_attack_list, parse_attack_spec
from .batch import batch_detect, batch_embed
from .benchmark import run_benchmark
from .data import load_image, load_training_images, save_image, training_dataset_path
from .report import format_records_table, write_benchmark_bundle, write_records_csv, write_records_json
from .runtime import WatermarkError, get_engine
from .visualize import plot_roc_curves, save_comparison


# --------------------------------------------------------------------------- #
# 辅助
# --------------------------------------------------------------------------- #
def _reconfigure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001 - 非 TextIOWrapper 时忽略
            pass


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    raise TypeError(f"不可序列化类型: {type(obj)!r}")


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=_json_default))


def _fail(message: str) -> int:
    print(f"错误: {message}", file=sys.stderr)
    return 2


# --------------------------------------------------------------------------- #
# 子命令实现
# --------------------------------------------------------------------------- #
def cmd_info(args: argparse.Namespace) -> int:
    engine = get_engine()
    info = engine.info()
    info["version"] = __version__
    info["attacks"] = list_attacks()
    info["default_battery"] = [spec.label for spec in DEFAULT_BATTERY]
    if args.json:
        _print_json(info)
        return 0
    print(f"dctwm {info['version']} —— DCT 中频扩频零比特水印工具")
    print(f"项目根目录: {info['root']}")
    print(f"后端框架  : {info['backend_path']}")
    print(f"提交实现  : {info['submission_path']}")
    print(f"块大小 BLOCK={info['block_size']}  强度 ALPHA={info['alpha']}  PN 种子 SEED={info['seed']}")
    print(f"主频带位置: {info['selected_positions']}")
    print(f"辅助频带  : {info['extra_positions']}")
    print(f"可用攻击  : {', '.join(a['name'] for a in info['attacks'])}")
    print(f"默认电池  : {'; '.join(info['default_battery'])}")
    return 0


def cmd_embed(args: argparse.Namespace) -> int:
    engine = get_engine()
    image = load_image(args.input)
    result = engine.embed_with_quality(image)
    out_path = Path(args.output) if args.output else Path("outputs") / f"{Path(args.input).stem}_wm.png"
    save_image(out_path, result.embedded)
    payload: dict[str, Any] = {
        "input": str(Path(args.input)),
        "output": str(out_path),
        **result.summary(),
    }
    if args.panel:
        panel_path = save_comparison(args.panel, image, result.embedded)
        payload["panel"] = str(panel_path)
    if args.json:
        _print_json(payload)
    else:
        print(f"已嵌入水印: {out_path}")
        print(f"PSNR = {result.psnr:.2f} dB, SSIM = {result.ssim:.4f}, 改动像素 = {result.changed_pixels}")
        if args.panel:
            print(f"对比图: {args.panel}")
    return 0


def cmd_detect(args: argparse.Namespace) -> int:
    engine = get_engine()
    image = load_image(args.input)
    prob = engine.detect(image)
    payload = {"input": str(Path(args.input)), "watermark_probability": prob}
    if args.json:
        _print_json(payload)
    else:
        print(f"watermark_probability = {prob:.6f}")
    return 0


def cmd_attack(args: argparse.Namespace) -> int:
    image = load_image(args.input)
    spec = parse_attack_spec(args.attack)
    attacked = spec.build()(image)
    out_path = Path(args.output) if args.output else Path("outputs") / f"{Path(args.input).stem}_{spec.name}.png"
    save_image(out_path, attacked)
    payload = {
        "input": str(Path(args.input)),
        "attack": spec.label,
        "output": str(out_path),
        "shape": list(attacked.shape),
    }
    if args.json:
        _print_json(payload)
    else:
        print(f"已施加攻击 {spec.label} 并保存: {out_path}")
    return 0


def cmd_benchmark(args: argparse.Namespace) -> int:
    engine = get_engine()
    images = load_training_images(args.images, root=engine.root)
    attacks = parse_attack_list(args.attacks) if args.attacks else None

    def progress(stage: str, done: int, total: int) -> None:
        if args.quiet:
            return
        if stage.startswith("attack:") or done == total:
            print(f"  [{stage}] {done}/{total}", file=sys.stderr)

    report = run_benchmark(images, engine=engine, attacks=attacks, progress=progress)
    prefix = Path(args.out_prefix) if args.out_prefix else engine.root / "outputs" / "benchmark"
    bundle = write_benchmark_bundle(report, prefix)

    roc_path = None
    if args.roc:
        from .benchmark import evaluate_scores

        embedded = [engine.embed(img) for img in images]
        specs = attacks or [s for s in DEFAULT_BATTERY if s.label in {"clean", "JPEG(q=50)", "resize(x0.9)"}]
        curves = evaluate_scores(list(images), embedded, engine=engine, attacks=specs)
        roc_path = plot_roc_curves(curves, args.roc, title="ROC curves (practice set)")

    if args.save_samples:
        sample_dir = Path(args.save_samples)
        for i, img in enumerate(images[: min(3, len(images))]):
            res = engine.embed_with_quality(img)
            save_comparison(sample_dir / f"sample_{i:02d}_comparison.png", img, res.embedded)

    if not args.quiet:
        print(report.to_markdown())
        print(f"\n结果文件: {bundle.json}")
        print(f"          {bundle.markdown}")
        print(f"          {bundle.csv}")
        if roc_path:
            print(f"ROC  图 : {roc_path}")
    if args.json:
        _print_json(report.to_dict())
    return 0


def cmd_batch_embed(args: argparse.Namespace) -> int:
    engine = get_engine()
    records = batch_embed(
        args.input, args.output, suffix=args.suffix, fmt=args.format,
        recursive=not args.no_recursive, verify=args.verify, engine=engine,
        progress=None if args.quiet else (lambda i, n, name: print(f"[{i}/{n}] {name}", file=sys.stderr)),
    )
    if args.json_out:
        write_records_json(records, args.json_out)
    if args.csv_out:
        write_records_csv(records, args.csv_out)
    columns = [("input", "输入"), ("output", "输出"), ("psnr", "PSNR(dB)"), ("ssim", "SSIM")]
    if args.verify:
        columns.append(("probability", "检测概率"))
    print(format_records_table(records, columns, max_rows=20))
    print(f"共处理 {len(records)} 张图像，输出目录: {args.output}")
    return 0


def cmd_batch_detect(args: argparse.Namespace) -> int:
    engine = get_engine()
    records = batch_detect(
        args.input, recursive=not args.no_recursive, threshold=args.threshold, engine=engine,
        progress=None if args.quiet else (lambda i, n, name: print(f"[{i}/{n}] {name}", file=sys.stderr)),
    )
    if args.json_out:
        write_records_json(records, args.json_out)
    if args.csv_out:
        write_records_csv(records, args.csv_out)
    columns = [("name", "文件"), ("width", "宽"), ("height", "高"), ("watermark_probability", "水印概率")]
    if args.threshold is not None:
        columns.append(("above_threshold", "是否≥阈值"))
    print(format_records_table(records, columns, max_rows=20))
    print(f"共检测 {len(records)} 张图像。")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    from .application import run_demo

    summary = run_demo(
        args.out_dir, n_cases=args.cases, eval_images=args.eval_images,
        progress=None if args.quiet else (lambda msg: print(msg, file=sys.stderr)),
    )
    print(f"应用案例已生成: {summary['out_dir']}")
    print(f"  逐样本数: {len(summary['cases'])}  评测图像: {summary['report']['n_images']}  耗时: {summary['elapsed_seconds']} s")
    print(f"  案例报告: {summary['markdown']}")
    print(f"  基准结果: {summary['bundle']['json']}")
    print(f"  ROC 曲线: {summary['roc']}")
    return 0


def cmd_interactive(args: argparse.Namespace) -> int:
    from .interactive import run_interactive

    return run_interactive(get_engine())


# --------------------------------------------------------------------------- #
# 参数解析
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dctwm",
        description="dctwm —— DCT 中频扩频零比特水印工具（嵌入 / 检测 / 评测 / 批量处理 / 交互模式）",
    )
    parser.add_argument("--version", action="version", version=f"dctwm {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="<command>")

    p = sub.add_parser("info", help="显示引擎配置、算法参数与可用攻击")
    p.add_argument("--json", action="store_true", help="以 JSON 输出")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("embed", help="对单张图片嵌入水印")
    p.add_argument("input", help="输入图片路径")
    p.add_argument("-o", "--output", help="输出图片路径（默认 outputs/<name>_wm.png）")
    p.add_argument("--panel", help="另存 原图|嵌入图|差异 三拼对比图")
    p.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    p.set_defaults(func=cmd_embed)

    p = sub.add_parser("detect", help="对单张图片检测水印概率")
    p.add_argument("input", help="输入图片路径")
    p.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    p.set_defaults(func=cmd_detect)

    p = sub.add_parser("attack", help="对图片施加指定攻击（如 jpeg:quality=50）")
    p.add_argument("input", help="输入图片路径")
    p.add_argument("-a", "--attack", required=True, help="攻击描述，如 jpeg:quality=50 / gaussian_blur:sigma=1.0")
    p.add_argument("-o", "--output", help="输出图片路径")
    p.add_argument("--json", action="store_true", help="以 JSON 输出结果")
    p.set_defaults(func=cmd_attack)

    p = sub.add_parser("benchmark", help="在公开练习数据上运行基准评测")
    p.add_argument("-n", "--images", type=int, default=48, help="使用的练习图数量（默认 48）")
    p.add_argument("--attacks", help="自定义攻击列表，逗号分隔，如 'identity,jpeg:quality=50,resize:scale=0.9'")
    p.add_argument("--out-prefix", help="结果输出前缀（默认 outputs/benchmark）")
    p.add_argument("--roc", help="另存 ROC 曲线 PNG 的路径")
    p.add_argument("--save-samples", help="另存前 3 张对比面板到该目录")
    p.add_argument("--quiet", action="store_true", help="不打印进度与报告")
    p.add_argument("--json", action="store_true", help="额外以 JSON 打印报告")
    p.set_defaults(func=cmd_benchmark)

    p = sub.add_parser("batch-embed", help="批量嵌入整个目录的图片")
    p.add_argument("input", help="输入目录")
    p.add_argument("output", help="输出目录")
    p.add_argument("--suffix", default="_wm", help="输出文件名后缀（默认 _wm）")
    p.add_argument("--format", default="png", help="输出格式扩展名（默认 png）")
    p.add_argument("--verify", action="store_true", help="嵌入后立即检测并记录概率")
    p.add_argument("--no-recursive", action="store_true", help="不递归子目录")
    p.add_argument("--json-out", help="把记录写成 JSON 文件")
    p.add_argument("--csv-out", help="把记录写成 CSV 文件")
    p.add_argument("--quiet", action="store_true", help="不打印进度")
    p.set_defaults(func=cmd_batch_embed)

    p = sub.add_parser("batch-detect", help="批量检测整个目录的图片")
    p.add_argument("input", help="输入目录")
    p.add_argument("--threshold", type=float, default=None, help="可选的判定阈值")
    p.add_argument("--no-recursive", action="store_true", help="不递归子目录")
    p.add_argument("--json-out", help="把记录写成 JSON 文件")
    p.add_argument("--csv-out", help="把记录写成 CSV 文件")
    p.add_argument("--quiet", action="store_true", help="不打印进度")
    p.set_defaults(func=cmd_batch_detect)

    p = sub.add_parser("demo", help="运行端到端真实应用案例并生成图表与报告")
    p.add_argument("--out-dir", default="outputs/demo", help="输出目录（默认 outputs/demo）")
    p.add_argument("--cases", type=int, default=3, help="逐样本演示数量（默认 3）")
    p.add_argument("--eval-images", type=int, default=48, help="基准评测图像数量（默认 48）")
    p.add_argument("--quiet", action="store_true", help="不打印进度")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("interactive", help="启动交互式菜单模式")
    p.set_defaults(func=cmd_interactive)

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI 主函数；返回进程退出码。"""
    _reconfigure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (WatermarkError, ValueError, KeyError, OSError) as exc:
        return _fail(str(exc))
    except KeyboardInterrupt:
        print("\n已中断。", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())