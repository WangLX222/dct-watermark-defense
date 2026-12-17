#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""统计本仓库「独立开发代码行数」，剔除课程题包提供的第三方/框架代码。

行数口径（通过 Python 标准库 ``ast`` + ``tokenize`` 精确计算）：
  * 总行数：文件物理行数；
  * 空行：去除空白后为空的行；
  * 文档字符串行：模块/类/函数定义首条字符串表达式的行；
  * 注释行：仅含 ``#`` 注释的行；
  * **有效代码行**：包含真实语法/逻辑 token 的行（不含空行、纯注释、文档字符串）。

用法::

    python tools/count_loc.py                 # 在终端打印 Markdown 表格
    python tools/count_loc.py --write docs/LOC_REPORT.md
    python tools/count_loc.py --json
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import sys
import tokenize
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 统计分组：仅包含本项目独立编写的代码
GROUPS: list[tuple[str, list[str]]] = [
    ("核心库 dctwm/", ["dctwm/*.py"]),
    ("评测入口与提交实现", ["evaluate.py", "submission/blank.py"]),
    ("开发工具 tools/", ["tools/*.py"]),
    ("测试 tests/", ["tests/*.py"]),
    ("示例 examples/", ["examples/*.py"]),
]

# 不计入的外部/课程提供文件（仅列出其规模作对照）
EXCLUDED: list[str] = [
    "backend/code/defense-backend.py",
    "backend/code/dataset.py",
    "judge_runtime.py",
]

_NON_CODE_TOKENS = {
    tokenize.COMMENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENCODING,
    tokenize.ENDMARKER,
}


@dataclass
class FileStats:
    path: str
    group: str
    total: int
    blank: int
    comment: int
    docstring: int
    code: int


def _docstring_lines(text: str) -> set[int]:
    """返回作为模块/类/函数文档字符串的行号集合。"""
    lines: set[int] = set()
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return lines
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                if isinstance(body[0].value.value, str):
                    start = body[0].lineno
                    end = getattr(body[0], "end_lineno", start)
                    lines.update(range(start, end + 1))
    return lines


def count_file(path: Path, group: str, root: Path = ROOT) -> FileStats:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    total = len(lines)
    blank = sum(1 for line in lines if not line.strip())
    doc_lines = _docstring_lines(text)

    code_lines: set[int] = set()
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type in _NON_CODE_TOKENS:
                continue
            span = set(range(tok.start[0], tok.end[0] + 1))
            if tok.type == tokenize.STRING and span and span.issubset(doc_lines):
                continue
            code_lines.update(ln for ln in span if 1 <= ln <= total)
    except (tokenize.TokenError, IndentationError):
        # 极端情况下回退到逐行粗判
        for i, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and i not in doc_lines:
                code_lines.add(i)

    code = len(code_lines)
    docstring = len(doc_lines - code_lines)
    comment = max(0, total - blank - code - docstring)
    rel = str(path.relative_to(root)).replace("\\", "/")
    return FileStats(
        path=rel, group=group, total=total, blank=blank,
        comment=comment, docstring=docstring, code=code,
    )


def collect(root: Path = ROOT) -> dict:
    groups_out = []
    all_files: list[FileStats] = []
    for group_name, patterns in GROUPS:
        seen: set[Path] = set()
        files: list[FileStats] = []
        for pattern in patterns:
            for path in sorted(root.glob(pattern)):
                if path in seen or not path.is_file():
                    continue
                seen.add(path)
                if "__pycache__" in path.parts:
                    continue
                files.append(count_file(path, group_name, root))
        groups_out.append({"name": group_name, "files": files})
        all_files.extend(files)

    excluded_files: list[FileStats] = []
    for rel in EXCLUDED:
        path = root / rel
        if path.is_file():
            excluded_files.append(count_file(path, "不计入", root))

    def _totals(files: list[FileStats]) -> dict[str, int]:
        return {
            "files": len(files),
            "total": sum(f.total for f in files),
            "blank": sum(f.blank for f in files),
            "comment": sum(f.comment for f in files),
            "docstring": sum(f.docstring for f in files),
            "code": sum(f.code for f in files),
        }

    core_names = {"核心库 dctwm/", "评测入口与提交实现", "开发工具 tools/", "示例 examples/"}
    core_files = [f for f in all_files if f.group in core_names]
    prod_files = [f for f in all_files if f.group in {"核心库 dctwm/", "评测入口与提交实现"}]
    test_files = [f for f in all_files if f.group == "测试 tests/"]
    return {
        "root": str(root),
        "groups": groups_out,
        "total": _totals(all_files),
        "core_no_tests": _totals(core_files),
        "production": _totals(prod_files),
        "tests": _totals(test_files),
        "excluded": excluded_files,
    }


def render_markdown(data: dict) -> str:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    lines = [
        "# 代码行数统计报告",
        "",
        f"- 统计时间：{now}",
        "- 统计工具：`tools/count_loc.py`（基于 `ast` + `tokenize`，可复现）",
        "- 统计口径：仅统计本项目独立编写的代码；课程题包提供的后端框架与运行时（见文末）不计入。",
        "- 有效代码行 = 含真实语法/逻辑 token 的行（剔除空行、纯注释行与文档字符串行）。",
        "",
        "## 1. 分组汇总",
        "",
        "| 文件组 | 文件数 | 总行数 | 空行 | 注释行 | 文档字符串行 | 有效代码行 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for g in data["groups"]:
        files = g["files"]
        if not files:
            continue
        lines.append(
            f"| {g['name']} | {len(files)} | {sum(f.total for f in files)} | {sum(f.blank for f in files)} | "
            f"{sum(f.comment for f in files)} | {sum(f.docstring for f in files)} | {sum(f.code for f in files)} |"
        )
    t = data["total"]
    lines.append(
        f"| **独立开发合计** | **{t['files']}** | **{t['total']}** | **{t['blank']}** | "
        f"**{t['comment']}** | **{t['docstring']}** | **{t['code']}** |"
    )
    lines.extend(
        [
            "",
            "其中：",
            "",
            f"- 功能源码（`dctwm/` + `evaluate.py` + `submission/blank.py` + `tools/` + `examples/`，不含测试）："
            f"**{data['core_no_tests']['files']} 个文件、有效代码 {data['core_no_tests']['code']} 行**；",
            f"- 其中仅 `dctwm/` 库与 `submission/blank.py` 算法实现："
            f"{data['production']['files']} 个文件、有效代码 {data['production']['code']} 行；",
            f"- 单元测试（`tests/`）：{data['tests']['files']} 个文件、有效代码 {data['tests']['code']} 行。",
            "",
            "## 2. 文件明细",
            "",
            "| 文件 | 总行数 | 空行 | 注释行 | 文档字符串行 | 有效代码行 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for g in data["groups"]:
        for f in g["files"]:
            lines.append(
                f"| `{f.path}` | {f.total} | {f.blank} | {f.comment} | {f.docstring} | {f.code} |"
            )
    lines.extend(
        [
            "",
            "## 3. 不计入统计的课程题包提供文件（仅作对照）",
            "",
            "| 文件 | 总行数 | 说明 |",
            "|---|---:|---|",
        ]
    )
    notes = {
        "backend/code/defense-backend.py": "题包提供的 DCT/YCbCr/erf 公共框架",
        "backend/code/dataset.py": "题包提供的练习数据加载器",
        "judge_runtime.py": "题包提供的模块合成运行时",
    }
    for f in data["excluded"]:
        lines.append(f"| `{f.path}` | {f.total} | {notes.get(f.path, '课程题包提供')} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="统计独立开发代码行数（排除第三方/课程框架）")
    ap.add_argument("--root", default=str(ROOT), help="仓库根目录")
    ap.add_argument("--write", help="把 Markdown 报告写入指定路径")
    ap.add_argument("--json", action="store_true", help="输出 JSON 数据")
    args = ap.parse_args(argv)

    data = collect(Path(args.root).resolve())
    md = render_markdown(data)
    if args.write:
        out = Path(args.write)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(f"已写入: {out}")
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=lambda o: asdict(o)))
    else:
        print(md)

    minimum = 1000
    ok = data["core_no_tests"]["code"] >= minimum
    print(
        f"\n独立开发有效代码行（不含测试）: {data['core_no_tests']['code']} 行 "
        f"（要求 ≥{minimum} 行）-> {'满足' if ok else '未满足'}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())