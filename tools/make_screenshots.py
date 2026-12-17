#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成证据截图：源码截图（带行号与语法着色）与终端文本截图。

所有图片由 Pillow 直接绘制为 PNG，输出到 ``docs/images/``：
  * ``code_XX_*.png`` —— 独立开发的核心源码截图（带行号）；
  * ``shot_loc_report.png`` / ``shot_security_scan.png`` / ``shot_git_contrib.png`` / ``shot_cli_demo.png``
    —— 终端文本类证据截图。

用法::

    python tools/make_screenshots.py
"""
from __future__ import annotations

import argparse
import io
import sys
import tokenize
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------- #
# 字体
# --------------------------------------------------------------------------- #
_FONT_CANDIDATES = (
    ("C:/Windows/Fonts/simsun.ttc", 1),      # NSimSun：中文/英文等宽
    ("C:/Windows/Fonts/simsun.ttc", 0),      # SimSun
    ("C:/Windows/Fonts/msyh.ttc", 0),        # Microsoft YaHei
    ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 0),
    ("/System/Library/Fonts/Menlo.ttc", 0),
)


def _font(size: int):
    from PIL import ImageFont

    for path, index in _FONT_CANDIDATES:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size, index=index)
            except OSError:
                continue
    return ImageFont.load_default()


# --------------------------------------------------------------------------- #
# 语法着色
# --------------------------------------------------------------------------- #
_COLOR_DEFAULT = "#D4D4D4"
_COLOR_KEYWORD = "#569CD6"
_COLOR_STRING = "#CE9178"
_COLOR_COMMENT = "#6A9955"
_COLOR_NUMBER = "#B5CEA8"
_COLOR_FUNC = "#DCDCAA"
_COLOR_DECORATOR = "#C586C0"

_KEYWORDS = {
    "def", "class", "return", "if", "elif", "else", "for", "while", "in", "not",
    "and", "or", "import", "from", "as", "with", "try", "except", "finally",
    "raise", "pass", "break", "continue", "lambda", "yield", "True", "False", "None",
    "is", "async", "await", "global", "nonlocal", "assert", "del",
}


def _spans_by_row(source: str) -> dict[int, list[tuple[int, int, str]]]:
    """返回 行号 -> [(起始列, 结束列, 颜色)] 的着色区间。"""
    spans: dict[int, list[tuple[int, int, str]]] = {}
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError):
        return spans
    prev_name = ""
    for tok in tokens:
        ttype, text, start, end = tok.type, tok.string, tok.start, tok.end
        color = None
        if ttype == tokenize.COMMENT:
            color = _COLOR_COMMENT
        elif ttype == tokenize.STRING:
            color = _COLOR_STRING
        elif ttype == tokenize.NUMBER:
            color = _COLOR_NUMBER
        elif ttype == tokenize.NAME:
            if text in _KEYWORDS:
                color = _COLOR_KEYWORD
            elif prev_name == "def":
                color = _COLOR_FUNC
        if color is None:
            prev_name = text if ttype == tokenize.NAME else ""
            continue
        if ttype in (tokenize.NAME, tokenize.OP):
            prev_name = text
        else:
            prev_name = ""
        # 多行 token 按行拆分着色区间
        pieces = text.split("\n")
        for i, piece in enumerate(pieces):
            row = start[0] + i
            if i == 0:
                col_s = start[1]
            else:
                col_s = 0
            col_e = col_s + len(piece)
            if piece:
                spans.setdefault(row, []).append((col_s, col_e, color))
    return spans


def _line_segments(text: str, row: int, spans: dict[int, list[tuple[int, int, str]]]):
    """把一行拆为 ``[(片段文本, 颜色)]``，未被着色覆盖的区间用默认色。"""
    ranges = sorted(spans.get(row, []), key=lambda item: item[0])
    segments: list[tuple[str, str]] = []
    cursor = 0
    for col_s, col_e, color in ranges:
        col_s = max(0, min(col_s, len(text)))
        col_e = max(col_s, min(col_e, len(text)))
        if col_s > cursor:
            segments.append((text[cursor:col_s], _COLOR_DEFAULT))
        if col_e > col_s:
            segments.append((text[col_s:col_e], color))
        cursor = max(cursor, col_e)
    if cursor < len(text):
        segments.append((text[cursor:], _COLOR_DEFAULT))
    return segments or [(text, _COLOR_DEFAULT)]


# --------------------------------------------------------------------------- #
# 代码截图
# --------------------------------------------------------------------------- #
def render_code_png(
    source: str,
    out_path: Path,
    *,
    title: str,
    start_line: int = 1,
    end_line: int | None = None,
    font_size: int = 18,
) -> Path:
    """把源码指定行范围渲染为带行号、语法着色的代码截图。"""
    from PIL import Image, ImageDraw

    all_lines = source.splitlines()
    total = len(all_lines)
    start_line = max(1, min(start_line, total))
    end_line = total if end_line is None else max(start_line, min(end_line, total))
    spans = _spans_by_row(source)

    font = _font(font_size)
    title_font = _font(max(12, font_size - 2))
    line_h = int(round(font_size * 1.6))
    pad = 20
    title_h = 40
    gutter_digits = len(str(end_line))
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    digit_w = probe.textlength("0", font=font)
    gutter_w = int(gutter_digits * digit_w + 26)

    code_lines_px = []
    for lineno in range(start_line, end_line + 1):
        text = all_lines[lineno - 1].replace("\t", "    ")
        code_lines_px.append((lineno, text, probe.textlength(text, font=font)))
    max_px = max([px for _, _, px in code_lines_px] + [600])
    width = int(max(860, pad * 2 + gutter_w + max_px + 24))
    height = int(title_h + pad + len(code_lines_px) * line_h + pad)

    image = Image.new("RGB", (width, height), "#1E1E1E")
    draw = ImageDraw.Draw(image)
    # 标题栏
    draw.rectangle([0, 0, width, title_h], fill="#323233")
    for i, color in enumerate(("#FF5F56", "#FFBD2E", "#27C93F")):
        cx = 20 + i * 22
        draw.ellipse([cx - 6, title_h // 2 - 6, cx + 6, title_h // 2 + 6], fill=color)
    draw.text((96, 10), title, fill="#CCCCCC", font=title_font)

    y = title_h + pad
    for lineno, text, _ in code_lines_px:
        num_text = str(lineno)
        num_w = draw.textlength(num_text, font=font)
        draw.text((pad + gutter_w - 14 - num_w, y), num_text, fill="#858585", font=font)
        draw.line([(pad + gutter_w - 8, y + 2), (pad + gutter_w - 8, y + line_h - 4)], fill="#3C3C3C", width=1)
        x = pad + gutter_w + 8
        for piece, color in _line_segments(text, lineno, spans):
            draw.text((x, y), piece, fill=color, font=font)
            x += draw.textlength(piece, font=font)
        y += line_h

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, format="PNG")
    return out


def find_line(source: str, needle: str) -> int:
    """返回 ``needle`` 第一次出现处的 1-based 行号；找不到返回 1。"""
    idx = source.find(needle)
    if idx < 0:
        return 1
    return source[:idx].count("\n") + 1


# --------------------------------------------------------------------------- #
# 终端文本截图
# --------------------------------------------------------------------------- #
def _wrap_line(text: str, font, draw, max_px: float) -> list[str]:
    if draw.textlength(text, font=font) <= max_px:
        return [text]
    chunks: list[str] = []
    current = ""
    for ch in text:
        if draw.textlength(current + ch, font=font) > max_px and current:
            chunks.append(current)
            current = "    " + ch if ch != " " else "    "
        else:
            current += ch
    if current:
        chunks.append(current)
    return chunks


def render_terminal_png(
    text: str,
    out_path: Path,
    *,
    title: str,
    font_size: int = 15,
    max_width: int = 1560,
) -> Path:
    """把终端文本渲染为深色终端风格截图（自动折行）。"""
    from PIL import Image, ImageDraw

    font = _font(font_size)
    title_font = _font(max(12, font_size - 1))
    line_h = int(round(font_size * 1.55))
    pad = 18
    title_h = 36
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    max_text_px = max_width - pad * 2

    wrapped: list[tuple[str, str]] = []
    for raw in text.replace("\r\n", "\n").split("\n"):
        expanded = raw.replace("\t", "    ")
        for chunk in _wrap_line(expanded, font, probe, max_text_px):
            color = "#D4D4D4"
            stripped = chunk.strip()
            if stripped.startswith("#") or stripped.startswith("="):
                color = "#4FC1FF"
            if "通过" in chunk or "PASS" in chunk or "满足" in chunk:
                color = "#6A9955"
            if stripped.startswith("$") or stripped.startswith("PS "):
                color = "#DCDCAA"
            wrapped.append((chunk, color))
    if not wrapped:
        wrapped = [("", "#D4D4D4")]

    text_width_px = max(probe.textlength(chunk, font=font) for chunk, _ in wrapped)
    width = int(max(860, min(max_width, pad * 2 + text_width_px + 12)))
    height = int(title_h + pad + len(wrapped) * line_h + pad)

    image = Image.new("RGB", (width, height), "#0C0C0C")
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, width, title_h], fill="#2D2D2D")
    for i, color in enumerate(("#FF5F56", "#FFBD2E", "#27C93F")):
        cx = 20 + i * 22
        draw.ellipse([cx - 6, title_h // 2 - 6, cx + 6, title_h // 2 + 6], fill=color)
    draw.text((96, 9), title, fill="#CCCCCC", font=title_font)

    y = title_h + pad
    for chunk, color in wrapped:
        draw.text((pad, y), chunk, fill=color, font=font)
        y += line_h
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, format="PNG")
    return out


# --------------------------------------------------------------------------- #
# 批量生成
# --------------------------------------------------------------------------- #
CODE_SHOTS: list[tuple[str, str, str | None, int]] = [
    # (源码相对路径, 输出文件名, 起始定位文本（None 表示第 1 行）, 行数)
    ("submission/blank.py", "code_01_submission_blank_defense.png", "def defense(", 44),
    ("submission/blank.py", "code_02_submission_blank_detect.png", "def detect(", 36),
    ("dctwm/runtime.py", "code_03_runtime_engine.png", "class WatermarkEngine", 105),
    ("dctwm/metrics.py", "code_04_metrics_ssim.png", "def ssim(", 55),
    ("dctwm/attacks.py", "code_05_attacks_jpeg_blur.png", "def jpeg_compress(", 55),
    ("dctwm/cli.py", "code_06_cli_benchmark.png", "def cmd_benchmark(", 60),
]

TEXT_SHOTS: list[tuple[str, str, str]] = [
    ("docs/LOC_REPORT.md", "shot_loc_report.png", "python tools/count_loc.py --write docs/LOC_REPORT.md"),
    ("docs/SECURITY_AUDIT.md", "shot_security_scan.png", "python tools/security_scan.py --write docs/SECURITY_AUDIT.md"),
    ("docs/CLI_DEMO.txt", "shot_cli_demo.png", "dctwm CLI session (demo / detect / batch)"),
    ("docs/CONTRIBUTORS.md", "shot_git_contrib.png", "git contribution record (git shortlog / git log)"),
]


def main(argv: Iterable[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="生成代码与终端证据截图")
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args(list(argv) if argv is not None else None)
    root = Path(args.root).resolve()
    out_dir = root / "docs" / "images"
    out_dir.mkdir(parents=True, exist_ok=True)

    made: list[Path] = []
    for rel, filename, anchor, n_lines in CODE_SHOTS:
        path = root / rel
        if not path.is_file():
            print(f"[skip] 缺少源码: {rel}")
            continue
        source = path.read_text(encoding="utf-8")
        start = find_line(source, anchor) if anchor else 1
        total = len(source.splitlines())
        end = min(total, start + n_lines - 1)
        title = f"{rel}  (L{start}-L{end})"
        made.append(render_code_png(source, out_dir / filename, title=title, start_line=start, end_line=end))
        print(f"生成: docs/images/{filename}  ({title})")

    for rel, filename, title in TEXT_SHOTS:
        path = root / rel
        if not path.is_file():
            print(f"[skip] 缺少文本: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        made.append(render_terminal_png(text, out_dir / filename, title=title))
        print(f"生成: docs/images/{filename}")

    print(f"共生成 {len(made)} 张截图 -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())