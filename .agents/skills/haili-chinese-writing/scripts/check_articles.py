#!/usr/bin/env python3
"""Structural editorial preflight; does not fact-check claims or fetch URLs."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


def lint(a):
    hook = a.get("hook", "").strip()
    if hook.startswith("“") and hook.endswith("”"):
        hook = hook[1:-1]
    if not 25 <= len(hook) <= 28:
        yield f"导语 {len(hook)} 字，要求 25–28 字（不含成对外引号）"
    subtitle = a.get("opening_subtitle", "").strip()
    if not 12 <= len(subtitle) <= 16 or subtitle.startswith(('“', '"')) or subtitle.endswith(('”', '"')):
        yield "片头小标题须 12–16 字、不带外引号"
    if subtitle == a.get("title") or (hook and subtitle == hook):
        yield "片头小标题重复"
    if a.get("header_style") != "xiumi_sprite":
        yield "章节角标须使用 xiumi_sprite"
    blocks = a.get("blocks", [])
    chapters = [str(b.get("number", "")) for b in blocks if b.get("type") == "section_header"]
    n = {"三大点": 3, "四大点": 4, "五大点": 5}.get(a.get("category"), 0)
    if not n or chapters != [f"{i:02}" for i in range(1, n + 1)]:
        yield f"归类与章节编号不符：{chapters}"
    if not blocks or blocks[-1].get("type") != "cta_line" or any(x in blocks[-1].get("text", "") for x in ("~", "～")):
        yield "正文最后一块须为不带波浪号的咨询行"
    for b in blocks:
        if b.get("type") == "image" and not re.fullmatch(r"图源：[^\n]+ · [^\n]+", b.get("caption", "")):
            yield "配图需单行图源（作者 · 协议）"
        if b.get("type") == "source_note":
            if not b.get("items"):
                yield "资料来源为空"
            for item in b.get("items", []):
                url = item.get("url", "")
                try:
                    p = urlsplit(url)
                    ok = p.scheme == "https" and p.hostname and not (p.username or p.password) and not re.search(r"\s", url)
                except ValueError:
                    ok = False
                if not ok or not item.get("label", "").strip():
                    yield "资料来源须含短标签与可用 HTTPS 地址"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    paths = sorted({p for arg in args.paths for p in (arg.glob("*.json") if arg.is_dir() else [arg])})
    if not paths:
        parser.error("没有找到文章 JSON")
    count = 0
    for path in paths:
        try:
            issues = list(lint(json.loads(path.read_text(encoding="utf-8"))))
        except (OSError, ValueError, AttributeError, TypeError) as e:
            issues = [str(e)]
        count += len(issues)
        for issue in issues:
            print(f"{path.name}: {issue}")
    print(f"核对 {len(paths)} 篇；结构问题 {count} 项（不代替事实核验）")
    return int(bool(count))


if __name__ == "__main__":
    raise SystemExit(main())
