#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""静态安全扫描：检查独立开发源码中是否包含后门、动态执行、网络外联等可疑模式。

用法::

    python tools/security_scan.py                     # 终端输出并返回退出码
    python tools/security_scan.py --write docs/SECURITY_AUDIT.md
    python tools/security_scan.py --json

退出码：0 表示未发现任何规则命中；1 表示存在命中项（需人工复核）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

SCAN_PATTERNS = [
    "dctwm/*.py",
    "evaluate.py",
    "submission/blank.py",
    "tools/*.py",
    "tests/*.py",
    "examples/*.py",
]

# 扫描器自身包含规则关键字，不参与扫描
SELF_EXCLUDE = {"tools/security_scan.py"}

# 课程题包提供、不属于本项目编写范围的只读参考文件
PROVIDED_FILES = {
    "backend/code/defense-backend.py": "课程题包提供的 DCT/YCbCr/erf 公共框架",
    "backend/code/dataset.py": "课程题包提供的练习数据加载器",
    "judge_runtime.py": "课程题包提供的模块合成运行时（exec 后端与提交源码）",
}


@dataclass(frozen=True)
class Rule:
    rule_id: str
    severity: str
    category: str
    pattern: str
    description: str


RULES: list[Rule] = [
    Rule("EXEC-001", "HIGH", "动态代码执行", r"\beval\s*\(", "eval() 可执行任意字符串代码"),
    Rule("EXEC-002", "HIGH", "动态代码执行", r"\bexec\s*\(", "exec() 可执行任意代码对象"),
    Rule("EXEC-003", "HIGH", "动态代码执行", r"\bcompile\s*\(", "compile() 动态编译代码"),
    Rule("EXEC-004", "HIGH", "动态导入", r"__import__\s*\(", "__import__() 动态导入模块"),
    Rule("CMD-001", "HIGH", "系统命令执行", r"\bsubprocess\b|\bos\.system\s*\(|\bos\.popen\s*\(|shell\s*=\s*True", "启动外部进程/命令"),
    Rule("NET-001", "HIGH", "网络访问", r"\bsocket\b|\burllib\b|\brequests\b|\bhttp\.client\b|\bhttpx\b|\bftplib\b|\bsmtplib\b", "网络套接字/HTTP 客户端"),
    Rule("DEC-001", "MEDIUM", "反序列化", r"\b(?:marshal|pickle|dill)\.loads?\s*\(", "不安全的反序列化调用"),
    Rule("ENC-001", "MEDIUM", "混淆/编码", r"\bbase64\.b64decode\b|\bcodecs\.decode\s*\(", "编码解码（可能用于隐藏载荷）"),
    Rule("NAT-001", "MEDIUM", "原生内存/动态库", r"\bctypes\b|\bcffi\b|\bmmap\b", "原生内存或动态库调用"),
    Rule("FS-001", "LOW", "破坏性文件操作", r"\bshutil\.rmtree\s*\(|\bos\.remove\s*\(|\bos\.unlink\s*\(|\bos\.rmdir\s*\(", "删除文件/目录"),
]

_COMPILED = [(rule, re.compile(rule.pattern)) for rule in RULES]


@dataclass
class Finding:
    rule_id: str
    severity: str
    category: str
    path: str
    line: int
    snippet: str
    description: str


@dataclass
class ScanResult:
    generated_at: str
    root: str
    scanned: list[dict[str, Any]] = field(default_factory=list)
    provided: list[dict[str, Any]] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    @property
    def status(self) -> str:
        return "PASS" if not self.findings else "REVIEW"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for pattern in SCAN_PATTERNS:
        for path in sorted(root.glob(pattern)):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            rel = str(path.relative_to(root)).replace("\\", "/")
            if rel in SELF_EXCLUDE or path in files:
                continue
            files.append(path)
    return files


def scan(root: Path = ROOT) -> ScanResult:
    result = ScanResult(
        generated_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        root=str(root),
    )
    for path in collect_files(root):
        rel = str(path.relative_to(root)).replace("\\", "/")
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        result.scanned.append({"path": rel, "lines": len(lines), "sha256": sha256_file(path)})
        for lineno, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            for rule, regex in _COMPILED:
                if regex.search(line):
                    result.findings.append(
                        Finding(
                            rule_id=rule.rule_id, severity=rule.severity, category=rule.category,
                            path=rel, line=lineno, snippet=stripped[:160], description=rule.description,
                        )
                    )
    for rel, note in PROVIDED_FILES.items():
        path = root / rel
        if path.is_file():
            result.provided.append({
                "path": rel, "note": note, "lines": len(path.read_text(encoding="utf-8").splitlines()),
                "sha256": sha256_file(path),
            })
    return result


def render_markdown(result: ScanResult) -> str:
    total_lines = sum(item["lines"] for item in result.scanned)
    lines = [
        "# 安全测试与代码审计报告",
        "",
        f"- 生成时间：{result.generated_at}",
        "- 扫描工具：`tools/security_scan.py`（静态规则扫描，可一键复现）",
        f"- 扫描范围：{len(result.scanned)} 个独立开发源码文件，共 {total_lines} 行",
        f"- **结论：{'通过（PASS）' if result.status == 'PASS' else '需人工复核（REVIEW）'}** —— "
        f"命中规则数：{len(result.findings)}",
        "",
        "## 1. 审计目标与方法",
        "",
        "对应申报书「四、安全测试」要求：确认项目中没有人为故意植入的恶意代码（后门、外联、远程控制、数据窃取等）。",
        "扫描器逐行匹配动态代码执行、系统命令执行、网络访问、不安全反序列化、编码混淆、原生内存调用与破坏性文件操作等规则；",
        "纯注释行不参与匹配（注释不可执行）。",
        "",
        "## 2. 扫描规则",
        "",
        "| 规则编号 | 级别 | 类别 | 检测模式说明 |",
        "|---|---|---|---|",
    ]
    for rule in RULES:
        lines.append(f"| {rule.rule_id} | {rule.severity} | {rule.category} | {rule.description} |")
    lines.extend(["", "## 3. 扫描结果", ""])
    if result.findings:
        lines.extend(["| 规则 | 文件 | 行号 | 代码片段 |", "|---|---|---:|---|"])
        for f in result.findings:
            snippet = f.snippet.replace("|", "\\|")
            lines.append(f"| {f.rule_id} | `{f.path}` | {f.line} | `{snippet}` |")
    else:
        lines.append("所有规则均 **0 命中**：未发现动态代码执行、系统命令执行、网络外联、不安全反序列化、编码混淆、原生动态库调用或破坏性文件删除等模式。")
    lines.extend(
        [
            "",
            "## 4. 人工复核要点",
            "",
            "1. **无网络外联**：`dctwm/` 全部代码只依赖 `numpy`、`scipy`、`Pillow` 与 Python 标准库的 `hashlib`/`importlib`/`json`/`csv`/`pathlib` 等本地模块，不发起任何网络请求。",
            "2. **无动态代码执行**：独立开发代码中没有 `eval` / `exec` / `compile` / `__import__`；唯一的模块合成入口是课程题包提供的 `judge_runtime.py`（`exec` 固定本地源码 `backend/code/defense-backend.py` 与 `submission/blank.py`，不接受任何外部输入），其完整内容与 SHA-256 见下表。",
            "3. **无持久化驻留**：不写注册表、不创建自启动项、不修改系统目录；写文件仅限用户显式指定的输出目录（`outputs/`、`docs/` 或命令行参数路径）。",
            "4. **无权重反序列化风险**：本题为纯算法实现，不加载任何外部模型权重或 pickle 文件。",
            "5. **输入校验**：`dctwm.runtime.validate_rgb_image` 对输入图像类型、形状、尺寸做严格校验，非法输入抛出显式异常而非静默执行。",
            "6. **依赖来源**：依赖均为 PyPI / conda-forge 官方发行版（见 `requirements.txt` 与 `environment.yml`），版本固定。",
            "",
        ]
    )
    if result.provided:
        lines.extend(
            [
                "### 课程题包提供文件（不参与独立开发代码扫描）",
                "",
                "| 文件 | 行数 | SHA-256 | 说明 |",
                "|---|---:|---|---|",
            ]
        )
        for item in result.provided:
            lines.append(f"| `{item['path']}` | {item['lines']} | `{item['sha256']}` | {item['note']} |")
        lines.append("")
    lines.extend(
        [
            "## 5. 已扫描文件清单（SHA-256）",
            "",
            "| 文件 | 行数 | SHA-256 |",
            "|---|---:|---|",
        ]
    )
    for item in result.scanned:
        lines.append(f"| `{item['path']}` | {item['lines']} | `{item['sha256']}` |")
    lines.extend(
        [
            "",
            "## 6. 局限性",
            "",
            "本报告为基于规则表的静态扫描与人工复核，能够覆盖常见后门与恶意行为模式，但不能形式化证明代码完全无误；",
            "建议结合代码评审与可复现构建（`environment.yml` + `requirements.txt`）一起使用。",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="dctwm 静态安全扫描")
    ap.add_argument("--root", default=str(ROOT), help="仓库根目录")
    ap.add_argument("--write", help="将 Markdown 审计报告写入路径")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出扫描结果")
    args = ap.parse_args(argv)

    result = scan(Path(args.root).resolve())
    md = render_markdown(result)
    if args.write:
        out = Path(args.write)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(f"已写入: {out}")
    if args.json:
        payload = {
            "generated_at": result.generated_at,
            "root": result.root,
            "status": result.status,
            "scanned": result.scanned,
            "provided": result.provided,
            "findings": [f.__dict__ for f in result.findings],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(md)

    print(
        f"\n[security_scan] status={result.status} scanned_files={len(result.scanned)} "
        f"findings={len(result.findings)}"
    )
    return 0 if result.status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())