#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
海荔留学 · 微信公众号 / 秀米多色系多版式排版生成器（零依赖）

支持：
- 11 套期刊与学院风配色主题（THEMES）
- 14 种浅色卡片底色（CARD_TONES）；正文黑色、标题和重点海荔深蓝
- 6 种开篇导语版式（OPENING_STYLES）+ 7 种章节头版式（HEADER_STYLES）+ 4 种重点强调样式（EMPHASIS_STYLES）
- 保持海荔固定开头动图与结尾单行 10 张 Offer 横滑展示不变
"""

from __future__ import annotations

import argparse
from datetime import date as _date
import html
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
BLOCKS_PATH = ROOT / "template_blocks.json"

# 文字只使用两种墨色（对齐秀米原版正文色 #3E3E3E + 海荔深蓝 #32436F）。主题色仅用于卡片、底纹和装饰线。
INK = "#3E3E3E"
NAVY = "#32436F"

# 海荔期刊体 · Editorial Fixed Style 锁定色板
ED = {
    "navy": NAVY,
    "panel": "#E8EDF6",
    "gold": "#C9A770",
    "stone": "#8A8A8A",
    "parchment": "#F8F4EE",
    "border": "#E2D9CC",
    "highlight": "#FDF0D8",
    "white": "#FFFFFF",
}

# 11 套多色系主题色板（供不同文章默认差异化 & 工作台一键整篇换色）
THEMES: dict[str, dict[str, str]] = {
    "navy": {
        "name": "海荔经典蓝",
        "primary": "#32436F",
        "dark": "#1E2E4F",
        "accent": "#E6B022",
        "soft": "#F3F5FA",
        "warm": "#FAF5EC",
        "border": "#C5D0E6",
        "tag": "#D95F3B",
        "hl": "#FFF1BF",
    },
    "teal": {
        "name": "剑桥湖海青",
        "primary": "#1D5D75",
        "dark": "#144355",
        "accent": "#DF8E34",
        "soft": "#EDF6F9",
        "warm": "#FCF5EA",
        "border": "#B7D5E0",
        "tag": "#C7682B",
        "hl": "#FCE8C5",
    },
    "burgundy": {
        "name": "常春藤酒红",
        "primary": "#7D2633",
        "dark": "#5A1A24",
        "accent": "#C9963B",
        "soft": "#FBF1F3",
        "warm": "#FAF4EB",
        "border": "#E2BFC5",
        "tag": "#A63847",
        "hl": "#F9E9CE",
    },
    "walnut": {
        "name": "胡桃暖咖金",
        "primary": "#63452C",
        "dark": "#46301E",
        "accent": "#CC8B28",
        "soft": "#FAF5EE",
        "warm": "#FDF5E4",
        "border": "#DFD0BD",
        "tag": "#A6612E",
        "hl": "#F9E6C2",
    },
    "slate_coral": {
        "name": "雾蓝撞珊瑚",
        "primary": "#354F69",
        "dark": "#25384B",
        "accent": "#DF6B50",
        "soft": "#F3F6F9",
        "warm": "#FDF1EC",
        "border": "#C4D0DC",
        "tag": "#D4593D",
        "hl": "#FCE3DA",
    },
    "crimson": {
        "name": "斯坦福绯红",
        "primary": "#8A202E",
        "dark": "#611520",
        "accent": "#C69232",
        "soft": "#FBF2F3",
        "warm": "#FAF5EB",
        "border": "#E4C2C7",
        "tag": "#784930",
        "hl": "#FAEBCD",
    },
    "emerald": {
        "name": "牛津松石绿",
        "primary": "#1E5B4C",
        "dark": "#154237",
        "accent": "#D19832",
        "soft": "#EDF7F4",
        "warm": "#FAF5EA",
        "border": "#B8DAD0",
        "tag": "#2A7A66",
        "hl": "#DDF2E9",
    },
    "charcoal": {
        "name": "普林斯顿黑金",
        "primary": "#2B303A",
        "dark": "#1E222A",
        "accent": "#DA8B25",
        "soft": "#F5F4F1",
        "warm": "#FDF3E3",
        "border": "#CFD0D4",
        "tag": "#C46B1C",
        "hl": "#FDE6BC",
    },
    "terracotta": {
        "name": "陶土琥珀棕",
        "primary": "#8A4229",
        "dark": "#632E1C",
        "accent": "#D89A2B",
        "soft": "#FCF2EC",
        "warm": "#FAF5EB",
        "border": "#E6C5B7",
        "tag": "#B85635",
        "hl": "#FDE6D4",
    },
    "plum": {
        "name": "紫金学院风",
        "primary": "#4E356B",
        "dark": "#38254E",
        "accent": "#D49B37",
        "soft": "#F5F1FA",
        "warm": "#FAF5EB",
        "border": "#CFC2E3",
        "tag": "#734D9E",
        "hl": "#EDE4FA",
    },
    "olive": {
        "name": "橄榄书院绿",
        "primary": "#425B33",
        "dark": "#2F4224",
        "accent": "#CE8C30",
        "soft": "#F2F6EE",
        "warm": "#FAF5EB",
        "border": "#C5D5B8",
        "tag": "#627E4B",
        "hl": "#E7F2DE",
    },
}

# 14 种卡片底色（打破单一蓝色卡片，支持同篇混搭与工作台单击换卡片底色）
CARD_TONES: dict[str, dict[str, Any]] = {
    "cream": {"name": "暖米羊皮纸", "bg": "#FAF5EC", "border": "#E5D6BF", "accent": "#9C6523", "head_bg": "#F2E7D5", "dark": False},
    "amber": {"name": "淡金琥珀底", "bg": "#FDF5E2", "border": "#E7CD96", "accent": "#AF6E11", "head_bg": "#F6E5BE", "dark": False},
    "mint": {"name": "薄荷松石底", "bg": "#EDF7F3", "border": "#B8DDD0", "accent": "#1D6350", "head_bg": "#DCEFE8", "dark": False},
    "peach": {"name": "珊瑚暖杏底", "bg": "#FDF2EC", "border": "#EAC5B4", "accent": "#B54A2B", "head_bg": "#F8E2D6", "dark": False},
    "rose": {"name": "樱砂浅绯底", "bg": "#FBF1F3", "border": "#E4C0C6", "accent": "#822433", "head_bg": "#F5DFE3", "dark": False},
    "sage": {"name": "茶绿豆沙底", "bg": "#F2F6EE", "border": "#C6D6B9", "accent": "#436032", "head_bg": "#E3ECDC", "dark": False},
    "lavender": {"name": "丁香浅紫底", "bg": "#F5F1FA", "border": "#D0C2E2", "accent": "#523772", "head_bg": "#EAE2F5", "dark": False},
    "sand": {"name": "燕麦浅咖底", "bg": "#F5F3EE", "border": "#D7D0C3", "accent": "#594A39", "head_bg": "#E9E4DA", "dark": False},
    "sky": {"name": "清爽冰青底", "bg": "#EDF6F9", "border": "#BBD8E3", "accent": "#1C5B75", "head_bg": "#DCECF2", "dark": False},
    "ice": {"name": "经典浅蓝底", "bg": "#F3F5FA", "border": "#C6D0E5", "accent": "#32436F", "head_bg": "#E4EAF5", "dark": False},
    # 兼容旧稿 dark_* 选项，改用同色系浅底保留金边。
    "dark_forest": {"name": "松针浅绿金边", "bg": "#E1EFE7", "border": "#D9AC54", "accent": "#398063", "head_bg": "#CFE5DA", "dark": False},
    "dark_burgundy": {"name": "蔷薇浅红金边", "bg": "#F9E5E6", "border": "#DFB05B", "accent": "#9F4856", "head_bg": "#F0D0D3", "dark": False},
    "dark_espresso": {"name": "奶咖浅棕金边", "bg": "#F6EADA", "border": "#DDA94E", "accent": "#875E3B", "head_bg": "#ECDAC3", "dark": False},
    "dark_charcoal": {"name": "珍珠灰金边", "bg": "#EBEDF1", "border": "#E09B36", "accent": "#616D7F", "head_bg": "#DCE1E8", "dark": False},
}

HEADER_STYLE_NAMES: dict[str, str] = {
    "pill_badge": "胶囊色带章节头",
    "circle_num": "圆章编号横排头",
    "big_num_overlap": "大数字叠排章节头",
    "folder_tab": "文件夹色签章节头",
    "side_bracket": "方框色带章节头",
    "top_rule_center": "居中对称章节头",
    "xiumi_sprite": "海荔原版图章 (01-05)",
}

OPENING_STYLE_NAMES: dict[str, str] = {
    "quote_center": "原版居中金句",
    "top_ribbon_box": "顶部色签导读框",
    "left_bar_note": "左竖线杂志导语",
    "double_frame": "双线画框导言",
    "dark_banner": "浅色横幅导读牌",
    "minimal_drop": "大引号书院导语",
}

FONT_SANS = (
    "-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', "
    "'Microsoft YaHei', 'Helvetica Neue', Arial, sans-serif"
)
FONT_SERIF = "Georgia, 'Times New Roman', 'Songti SC', serif"
ALLOWED_ALIGNS = {"left", "center", "right", "justify"}

BANNED_COLORS_IN_BODY = [
    "#ffca00",
    "rgb(255, 202, 0)",
    "rgb(255,202,0)",
    "#f84531",
    "#ff6b35",
    "#ec7540",
    "#f96e57",
    "#f9a902",
]
BANNED_PROPS_IN_BODY = ["text-shadow", "box-shadow", "border-style: wavy", "text-decoration-style: wavy"]
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")
ALLOWED_SYMBOLS = {"←", "→", "▸", "·", "—", "■"}


def esc(text: str) -> str:
    return html.escape(str(text), quote=False)


def normalize_quotes(text: str) -> str:
    text = re.sub(r'"([^"”]+)”', r"“\1”", text)
    text = re.sub(r'“([^"”]+)"', r"“\1”", text)
    return text


def get_ctx(article: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    theme_id = str(article.get("theme", "navy")).strip()
    if theme_id not in THEMES:
        theme_id = "navy"
    return {
        "cfg": cfg,
        "theme_id": theme_id,
        "theme": THEMES[theme_id],
        "opening_style": article.get("opening_style", "quote_center"),
        "header_style": article.get("header_style", "xiumi_sprite"),
        "emphasis_style": article.get("emphasis_style", "dashed_accent"),
        "cta_style": article.get("cta_style", "wavy_line"),
    }


def resolve_tone(tone_name: str | None, ctx: dict[str, Any], fallback: str = "cream") -> dict[str, Any]:
    if tone_name and tone_name in CARD_TONES:
        return CARD_TONES[tone_name]
    if fallback == "theme_soft":
        t = ctx["theme"]
        return {
            "name": t["name"],
            "bg": t["soft"],
            "border": t["border"],
            "accent": t["primary"],
            "head_bg": t["warm"],
            "dark": False,
        }
    if fallback == "theme_dark":
        t = ctx["theme"]
        return {
            "name": t["name"],
            "bg": t["soft"],
            "border": t["accent"],
            "accent": t["accent"],
            "head_bg": t["hl"],
            "dark": False,
        }
    return CARD_TONES.get(fallback, CARD_TONES["cream"])


def wrap_latin_numbers(escaped_html: str) -> str:
    parts = re.split(r"(<[^>]+>|&(?:[a-zA-Z]+|#\d+|#x[0-9a-fA-F]+);)", escaped_html)
    out = []
    for part in parts:
        if (part.startswith("<") and part.endswith(">")) or (part.startswith("&") and part.endswith(";")):
            out.append(part)
        else:
            out.append(
                re.sub(
                    r"([A-Za-z][A-Za-z0-9\-/+.]*(?:\s+[A-Za-z0-9\-/+.]+)*|\d+(?:\.\d+)?%?)",
                    lambda m: f'<span style="font-family: {FONT_SERIF};">{m.group(0)}</span>',
                    part,
                )
            )
    return "".join(out)


def _eval_rel_time(evt_iso: str, fallback: str, zero_text: str, suffix: str, ref: _date) -> str:
    try:
        y, m, d = (int(x) for x in evt_iso.split("-"))
        evt = _date(y, m, d)
    except Exception:
        return fallback
    diff = (ref - evt).days
    if diff < 0 or diff > 75:
        return fallback
    if diff <= 2:
        rel = zero_text
    elif diff <= 6:
        rel = "几天前"
    elif diff <= 13:
        rel = "上周"
    elif diff <= 20:
        rel = "上上周"
    elif diff <= 27:
        rel = "三周前"
    elif diff <= 45:
        rel = "一个月前"
    else:
        rel = "一个多月前"
    return rel + suffix


def _eval_phase_time(rules: list[dict[str, str]], ref: _date) -> str:
    for r in rules:
        before = r.get("before", "")
        if before == "default":
            return r.get("text", "")
        try:
            y, m, d = (int(x) for x in before.split("-"))
            if ref < _date(y, m, d):
                return r.get("text", "")
        except Exception:
            continue
    return rules[-1].get("text", "") if rules else ""


def expand_dynamic_time(safe: str) -> str:
    """Turn [[rel:...]] and [[phase:...]] tokens into live auto-calibrating spans."""
    if "[[" not in safe:
        return safe
    today = _date.today()

    def repl_rel(m: re.Match[str]) -> str:
        parts = m.group(1).split("|")
        evt_iso = parts[0].strip() if len(parts) > 0 else ""
        fallback = html.unescape(parts[1].strip()) if len(parts) > 1 else ""
        zero_text = html.unescape(parts[2].strip()) if len(parts) > 2 else "刚刚"
        suffix = html.unescape(parts[3]) if len(parts) > 3 else ""
        initial = _eval_rel_time(evt_iso, fallback, zero_text, suffix, today)
        return (
            f'<span data-hl-time="rel" data-date="{html.escape(evt_iso, quote=True)}" '
            f'data-fallback="{html.escape(fallback, quote=True)}" '
            f'data-zero="{html.escape(zero_text, quote=True)}" '
            f'data-suffix="{html.escape(suffix, quote=True)}">{html.escape(initial)}</span>'
        )

    def repl_phase(m: re.Match[str]) -> str:
        rules: list[dict[str, str]] = []
        for seg in m.group(1).split("|"):
            if "=" not in seg:
                continue
            k, v = seg.split("=", 1)
            rules.append({"before": k.strip(), "text": html.unescape(v.strip())})
        initial = _eval_phase_time(rules, today)
        rules_json = html.escape(json.dumps(rules, ensure_ascii=False), quote=True)
        return f'<span data-hl-time="phase" data-rules="{rules_json}">{html.escape(initial)}</span>'

    safe = re.sub(r"\[\[rel:([^\]]+)\]\]", repl_rel, safe)
    safe = re.sub(r"\[\[phase:([^\]]+)\]\]", repl_phase, safe)
    return safe


def render_inline_markup(text: str, ctx: dict[str, Any], mode: str, use_serif_nums: bool = True) -> str:
    text = normalize_quotes(str(text))
    safe = esc(text)

    if mode == "editorial":
        hl_style = (
            f"background-color: {ED['highlight']}; color: {NAVY}; "
            "padding: 1px 4px; border-radius: 2px; font-weight: 600; box-sizing: border-box;"
        )
        safe = re.sub(r"==(.+?)==", lambda m: f'<span style="{hl_style}">{m.group(1)}</span>', safe)
        safe = re.sub(r"__(.+?)__", lambda m: f'<strong style="color: {NAVY}; box-sizing: border-box;">{m.group(1)}</strong>', safe)
        safe = re.sub(r"\*\*(.+?)\*\*", lambda m: f'<strong style="color: {NAVY}; font-weight: 700; box-sizing: border-box;">{m.group(1)}</strong>', safe)
        safe = expand_dynamic_time(safe)
        if use_serif_nums:
            safe = wrap_latin_numbers(safe)
        return safe

    t = ctx["theme"]
    accent = t["accent"]
    hl_bg = t["hl"]
    emp = ctx.get("emphasis_style", "dashed_accent")

    if emp == "marker_sweep":
        hl_style = (
            f"color: {NAVY}; font-weight: 700; "
            f"background: linear-gradient(180deg, rgba(255,255,255,0) 56%, {hl_bg} 56%); "
            "padding: 0px 3px; box-sizing: border-box;"
        )
    elif emp == "tinted_bg":
        hl_style = (
            f"color: {NAVY}; font-weight: 700; background-color: {hl_bg}; "
            "padding: 1px 6px; border-radius: 3px; box-sizing: border-box;"
        )
    elif emp == "solid_underline":
        hl_style = (
            f"color: {NAVY}; font-weight: 700; "
            f"border-bottom: 2px solid {accent}; padding-bottom: 1px; box-sizing: border-box;"
        )
    else:
        hl_style = (
            f"color: {NAVY}; font-weight: 700; "
            f"border-bottom: 2px dashed {accent}; padding-bottom: 1px; box-sizing: border-box;"
        )

    safe = re.sub(
        r"==(.+?)==",
        lambda m: f'<strong data-hl-t="hl" style="{hl_style}">{m.group(1)}</strong>',
        safe,
    )
    safe = re.sub(
        r"__(.+?)__",
        lambda m: f'<strong data-hl-t="fg" style="color: {NAVY}; box-sizing: border-box;">{m.group(1)}</strong>',
        safe,
    )
    safe = re.sub(
        r"\*\*(.+?)\*\*",
        lambda m: f'<strong data-hl-t="fg" style="color: {NAVY}; font-weight: 700; box-sizing: border-box;">{m.group(1)}</strong>',
        safe,
    )
    safe = expand_dynamic_time(safe)
    return safe


def opening_heading(article: dict[str, Any]) -> str:
    """Original 16px HL headline, independent of the longer, themed hook."""
    title = article.get("opening_subtitle", "").strip().strip('“”"')
    if not title:
        return ""
    # The reference uses a half-width opening quote and a Chinese closing quote.
    return f"""
  <p data-hl-opening-subtitle="1" style="margin: 0px; padding: 0px 0px 64px; text-align: center; font-size: 16px; font-weight: 400; line-height: 2; letter-spacing: 0.5px; line-break: strict; text-wrap: balance; color: {NAVY}; box-sizing: border-box;"><strong style="font-weight: 700; box-sizing: border-box;">"{esc(title)}”</strong></p>"""


def render_opening(article: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    cfg = ctx["cfg"]
    gif = cfg["assets"]["opening_gif"]
    hook = article.get("hook", "")
    eyebrow = article.get("eyebrow", f"海荔留学观察 · {article.get('category', '深度拆解')}")

    opening = f"""  <section style="line-height: 0; text-align: center; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; box-sizing: border-box;">
      <img src="{gif['url']}" referrerpolicy="no-referrer" data-hl-fixed="1" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{gif['data_ratio']}" data-w="{gif['data_w']}" _width="100%">
    </section>
  </section>"""

    opening += opening_heading(article)

    if mode == "editorial":
        hook_html = render_inline_markup(hook, ctx, mode, use_serif_nums=False)
        return f"""{opening}
  <section style="margin-top: 14px; padding: 0px 22px 16px; box-sizing: border-box;">
    <section style="border-left: 3px solid {ED['navy']}; background-color: {ED['parchment']}; padding: 16px 18px; box-sizing: border-box;">
      <p style="margin: 0px 0px 8px; padding: 0px; font-size: 11px; letter-spacing: 0.16em; color: {NAVY}; font-family: {FONT_SERIF}; line-height: 1.4; box-sizing: border-box;">{esc(eyebrow)}</p>
      <p style="margin: 0px; padding: 0px; font-size: 17px; font-weight: 700; color: {NAVY}; line-height: 1.65; letter-spacing: 0.03em; text-align: left; box-sizing: border-box;">{hook_html}</p>
    </section>
  </section>"""

    t = ctx["theme"]
    primary = t["primary"]
    accent = t["accent"]
    ostyle = ctx.get("opening_style", "quote_center")
    hook_clean = hook.strip()
    hook_unquoted = hook_clean[1:-1] if (hook_clean.startswith("“") and hook_clean.endswith("”")) else hook_clean
    hook_html = render_inline_markup(hook_clean, ctx, mode)
    hook_inner = render_inline_markup(hook_unquoted, ctx, mode)

    if ostyle == "top_ribbon_box":
        lead_box = f"""  <section data-hl-card="1" style="margin: 16px 2px 18px; box-sizing: border-box;">
    <section style="padding-left: 14px; margin-bottom: -11px; position: relative; z-index: 1; box-sizing: border-box;">
      <span data-hl-t="bg" style="display: inline-block; background-color: {t['hl']}; color: {NAVY}; font-size: 11px; font-weight: 700; letter-spacing: 0.8px; padding: 3px 12px; border-radius: 3px; box-sizing: border-box;">{esc(eyebrow)}</span>
    </section>
    <section style="background-color: {t['warm']}; border: 1px solid {t['border']}; border-radius: 6px; padding: 20px 16px 14px; box-sizing: border-box;">
      <p data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; line-height: 1.85; letter-spacing: 0.4px; text-align: left; box-sizing: border-box;">{hook_html}</p>
    </section>
  </section>"""
    elif ostyle == "left_bar_note":
        lead_box = f"""  <section data-hl-card="1" style="margin: 14px 2px 18px; background-color: {t['soft']}; border-left: 4px solid {primary}; border-radius: 0px 6px 6px 0px; padding: 14px 16px; box-sizing: border-box;">
    <p data-hl-t="tag" style="margin: 0px 0px 6px; padding: 0px; font-size: 11px; font-weight: 700; letter-spacing: 1px; color: {NAVY}; box-sizing: border-box;">{esc(eyebrow)}</p>
    <p data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; line-height: 1.85; letter-spacing: 0.4px; text-align: left; box-sizing: border-box;">{hook_inner}</p>
  </section>"""
    elif ostyle == "double_frame":
        lead_box = f"""  <section data-hl-card="1" style="margin: 14px 2px 18px; padding: 4px; border: 1px solid {t['border']}; background-color: {t['warm']}; border-radius: 6px; box-sizing: border-box;">
    <section style="border: 1px dashed {accent}; border-radius: 4px; padding: 14px 15px; text-align: center; box-sizing: border-box;">
      <p style="margin: 0px 0px 6px; padding: 0px; font-size: 10.5px; font-weight: 700; letter-spacing: 1px; color: {NAVY}; box-sizing: border-box;">— {esc(eyebrow)} —</p>
      <p data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; line-height: 1.85; letter-spacing: 0.4px; text-align: center; box-sizing: border-box;">{hook_html}</p>
    </section>
  </section>"""
    elif ostyle == "dark_banner":
        lead_box = f"""  <section data-hl-card="1" style="margin: 14px 2px 18px; background-color: {t['soft']}; border-radius: 6px; padding: 15px 17px; box-sizing: border-box;">
    <p style="margin: 0px 0px 6px; padding: 0px; font-size: 11px; font-weight: 700; letter-spacing: 1px; color: {NAVY}; box-sizing: border-box;">▸ {esc(eyebrow)}</p>
    <p style="margin: 0px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; line-height: 1.85; letter-spacing: 0.4px; text-align: left; box-sizing: border-box;">{esc(hook_unquoted)}</p>
  </section>"""
    elif ostyle == "minimal_drop":
        lead_box = f"""  <section data-hl-card="1" style="margin: 12px 2px 18px; padding: 12px 16px 14px; background-color: {t['warm']}; border-top: 2px solid {primary}; border-bottom: 1px solid {t['border']}; box-sizing: border-box;">
    <p style="margin: 0px 0px 2px; padding: 0px; font-family: Georgia, serif; font-size: 26px; line-height: 1; font-weight: 700; color: {NAVY}; box-sizing: border-box;">“</p>
    <p data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; line-height: 1.85; letter-spacing: 0.4px; text-align: left; box-sizing: border-box;">{hook_inner}</p>
  </section>"""
    else:
        lead_box = f"""  <section data-hl-card="1" style="text-align: center; color: {NAVY}; letter-spacing: 0.5px; line-height: 2; margin: 14px 2px 18px; background-color: {t['soft']}; padding: 16px; border-radius: 6px; box-sizing: border-box;">
    <p data-hl-t="fg" style="margin: 0px; padding: 0px; color: {NAVY}; box-sizing: border-box;"><strong style="box-sizing: border-box;">{hook_html}</strong></p>
  </section>"""

    return f"{opening}\n{lead_box}"


def _wrap_ed_pad(inner: str, pad_top: str = "0px", pad_bottom: str = "0px") -> str:
    return (
        f'  <section style="padding: {pad_top} 22px {pad_bottom}; box-sizing: border-box;">\n'
        f"{inner}\n"
        f"  </section>"
    )


def render_paragraph(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    lines = block.get("lines") or [block.get("text", "")]
    raw_align = str(block.get("align", "justify")).strip().lower()
    align = raw_align if raw_align in ALLOWED_ALIGNS else "justify"

    if mode == "editorial":
        return "\n".join(
            f'  <section data-hl-p="1" style="padding: 0px 22px; margin: 0px 0px 18px; box-sizing: border-box;">\n'
            f'    <p style="white-space: normal; margin: 0px; padding: 0px; '
            f'font-size: 16px; line-height: 1.85; letter-spacing: 0.025em; '
            f'color: {INK}; text-align: {align}; box-sizing: border-box;">'
            f"{render_inline_markup(line, ctx, mode)}</p>\n"
            f"  </section>"
            for line in lines
        )

    return "\n".join(
        f'  <section data-hl-p="1" style="margin: 0px 0px 20px; text-align: {align}; letter-spacing: 0.5px; line-height: 2; padding: 0px 2px; box-sizing: border-box;">\n'
        f'    <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">{render_inline_markup(line, ctx, mode)}</p>\n'
        f"  </section>"
        for line in lines
    )


def render_bullets(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    items = block.get("items", [])
    if mode == "editorial":
        rows = "\n".join(
            f"""    <section data-hl-list-row="1" style="display: flex; flex-flow: row; align-items: flex-start; margin: 0px 0px 10px; box-sizing: border-box;">
      <span style="flex: 0 0 18px; color: {NAVY}; font-size: 14px; line-height: 1.85; box-sizing: border-box;">▸</span>
      <section style="flex: 1 1 0%; min-width: 0; box-sizing: border-box;"><p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.8; letter-spacing: 0.025em; color: {INK}; text-align: left; box-sizing: border-box;">{render_inline_markup(item, ctx, mode)}</p></section>
    </section>"""
            for item in items
        )
        return _wrap_ed_pad(rows, pad_top="2px", pad_bottom="12px")

    tone = resolve_tone(block.get("tone"), ctx, fallback="cream")
    rows = "\n".join(
        f"""      <section data-hl-list-row="1" style="display: flex; flex-flow: row; align-items: flex-start; gap: 8px; margin: 0px 0px 8px; box-sizing: border-box;">
        <span data-hl-t="fg" style="flex: 0 0 16px; color: {NAVY}; font-weight: 700; line-height: 1.9;">▸</span>
        <section style="flex: 1 1 0%; min-width: 0; box-sizing: border-box;"><p style="margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: {INK}; text-align: justify; box-sizing: border-box;">{render_inline_markup(item, ctx, mode)}</p></section>
      </section>"""
        for item in items
    )
    return f"""  <section data-hl-card="1" style="margin: 10px 2px 16px; padding: 14px 16px 8px; background-color: {tone['bg']}; border-left: 3px solid {tone['accent']}; border-radius: 0px 6px 6px 0px; box-sizing: border-box;">
{rows}
  </section>"""


def render_section_header(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    cfg = ctx["cfg"]
    num_raw = str(block.get("number", "01")).zfill(2)
    title_raw = block.get("title", "")
    kicker = block.get("kicker", "")

    if mode == "editorial":
        title = render_inline_markup(title_raw, ctx, mode, use_serif_nums=False)
        num_meta = cfg["assets"]["section_numbers"].get(num_raw)
        if num_meta:
            badge_inner = (
                f'<section style="text-align: left; line-height: 0; margin: 0px 0px 8px; box-sizing: border-box;">'
                f'<section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; '
                f'width: {num_meta["width_pct"]}; height: auto; box-sizing: border-box;">'
                f'<img src="{num_meta["url"]}" referrerpolicy="no-referrer" data-hl-fixed="1" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" '
                f'data-ratio="{num_meta["data_ratio"]}" data-w="{num_meta["data_w"]}" _width="100%">'
                f"</section></section>"
            )
        else:
            badge_inner = (
                f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 28px; color: {NAVY}; '
                f'font-family: {FONT_SERIF}; line-height: 1;">{esc(num_raw)}</p>'
            )
        kicker_html = (
            f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 11px; letter-spacing: 0.14em; '
            f'color: {NAVY}; font-family: {FONT_SERIF}; line-height: 1.3; box-sizing: border-box;">'
            f"{esc(kicker)}</p>"
            if kicker
            else ""
        )
        inner = f"""    <section style="border-top: 1px solid {ED['border']}; padding-top: 20px; box-sizing: border-box;">
      {badge_inner}{kicker_html}
      <p data-hl-sec-title="1" style="margin: 2px 0px 0px; padding: 0px; font-size: 19px; font-weight: 700; color: {NAVY}; line-height: 1.5; letter-spacing: 0.02em; text-align: left; box-sizing: border-box;">{title}</p>
      <section style="width: 28px; height: 2px; background-color: {ED['gold']}; margin-top: 10px; box-sizing: border-box;"></section>
    </section>"""
        return (
            f'  <section data-hl-sec="{esc(num_raw)}" data-hl-sec-style="editorial" style="padding: 22px 22px 16px; box-sizing: border-box;">\n'
            f"{inner}\n"
            f"  </section>"
        )

    t = ctx["theme"]
    primary = t["primary"]
    accent = t["accent"]
    hstyle = block.get("style") or ctx.get("header_style", "xiumi_sprite")
    title = render_inline_markup(title_raw, ctx, mode)
    data_attrs = f'data-hl-sec="{esc(num_raw)}" data-hl-sec-style="{esc(hstyle)}"'

    if hstyle == "pill_badge":
        return f"""  <section {data_attrs} style="margin: 26px 2px 12px; box-sizing: border-box;">
    <section style="margin-bottom: 8px; box-sizing: border-box;">
      <span data-hl-t="bg" style="display: inline-block; padding: 2px 11px; background-color: {t['hl']}; color: {NAVY}; font-size: 12px; font-weight: 700; letter-spacing: 1.5px; border-radius: 12px 12px 12px 2px; box-sizing: border-box;">PART {esc(num_raw)}</span>
      <span style="display: inline-block; width: 34px; height: 3px; background-color: {accent}; vertical-align: middle; margin-left: 8px; border-radius: 2px; box-sizing: border-box;"></span>
    </section>
    <p data-hl-sec-title="1" data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 19px; font-weight: 700; line-height: 1.55; letter-spacing: 0.5px; color: {NAVY}; box-sizing: border-box;">{title}</p>
  </section>"""

    if hstyle == "circle_num":
        return f"""  <section {data_attrs} style="margin: 26px 2px 12px; display: flex; flex-flow: row; align-items: center; gap: 12px; padding-bottom: 10px; border-bottom: 1px solid {t['border']}; box-sizing: border-box;">
    <section data-hl-t="bg" style="flex: 0 0 36px; width: 36px; height: 36px; border-radius: 50%; background-color: {t['hl']}; color: {NAVY}; text-align: center; line-height: 36px; font-size: 15px; font-weight: 700; font-family: Georgia, serif; box-sizing: border-box;">{esc(num_raw)}</section>
    <section style="flex: 1 1 0%; box-sizing: border-box;">
      <p data-hl-sec-title="1" data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 18.5px; font-weight: 700; line-height: 1.5; letter-spacing: 0.5px; color: {NAVY}; box-sizing: border-box;">{title}</p>
    </section>
  </section>"""

    if hstyle == "big_num_overlap":
        return f"""  <section {data_attrs} style="margin: 26px 2px 12px; box-sizing: border-box;">
    <p style="margin: 0px 0px -8px; padding: 0px; font-family: Georgia, 'Times New Roman', serif; font-size: 34px; font-weight: 700; line-height: 1; color: {NAVY}; letter-spacing: 1px; box-sizing: border-box;">{esc(num_raw)}<span style="font-size: 20px; color: {NAVY};">.</span></p>
    <section style="border-left: 3px solid {primary}; padding-left: 10px; box-sizing: border-box;">
      <p data-hl-sec-title="1" data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 19px; font-weight: 700; line-height: 1.55; letter-spacing: 0.5px; color: {NAVY}; box-sizing: border-box;">{title}</p>
    </section>
  </section>"""

    if hstyle == "folder_tab":
        return f"""  <section {data_attrs} style="margin: 26px 2px 12px; box-sizing: border-box;">
    <section style="border-bottom: 2px solid {primary}; margin-bottom: 10px; line-height: 1.4; box-sizing: border-box;">
      <span data-hl-t="bg" style="display: inline-block; background-color: {t['hl']}; color: {NAVY}; font-size: 12px; font-weight: 700; padding: 4px 12px; border-radius: 5px 5px 0px 0px; letter-spacing: 1px; box-sizing: border-box;">{esc(num_raw)} · 重点拆解</span>
    </section>
    <p data-hl-sec-title="1" data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 19px; font-weight: 700; line-height: 1.55; letter-spacing: 0.5px; color: {NAVY}; box-sizing: border-box;">{title}</p>
  </section>"""

    if hstyle == "side_bracket":
        return f"""  <section {data_attrs} style="margin: 26px 2px 12px; background-color: {t['warm']}; border: 1px solid {t['border']}; border-left: 4px solid {primary}; border-radius: 4px; padding: 10px 14px; display: flex; flex-flow: row; align-items: center; gap: 10px; box-sizing: border-box;">
    <span style="flex: 0 0 auto; font-family: Georgia, serif; font-size: 15px; font-weight: 700; color: {NAVY}; padding: 2px 7px; border: 1px solid {t['border']}; background-color: #ffffff; border-radius: 3px; box-sizing: border-box;">{esc(num_raw)}</span>
    <section style="flex: 1 1 0%; min-width: 0; box-sizing: border-box;"><p data-hl-sec-title="1" data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 18px; font-weight: 700; line-height: 1.5; letter-spacing: 0.5px; color: {NAVY}; box-sizing: border-box;">{title}</p></section>
  </section>"""

    if hstyle == "top_rule_center":
        return f"""  <section {data_attrs} style="margin: 28px 2px 14px; text-align: center; box-sizing: border-box;">
    <p style="margin: 0px 0px 4px; padding: 0px; font-family: Georgia, serif; font-size: 12px; font-weight: 700; letter-spacing: 2.5px; color: {NAVY}; box-sizing: border-box;">— SECTION {esc(num_raw)} —</p>
    <p data-hl-sec-title="1" data-hl-t="fg" style="margin: 0px; padding: 0px 8px; font-size: 19px; font-weight: 700; line-height: 1.55; letter-spacing: 0.5px; color: {NAVY}; text-align: center; box-sizing: border-box;">{title}</p>
    <section style="width: 36px; height: 3px; background-color: {accent}; margin: 8px auto 0px; border-radius: 2px; box-sizing: border-box;"></section>
  </section>"""

    # xiumi_sprite (original 01-05 sprite)
    num_meta = cfg["assets"]["section_numbers"].get(num_raw)
    if num_meta:
        badge_html = f"""    <section style="text-align: left; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
      <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: {num_meta['width_pct']}; height: auto; box-sizing: border-box;">
        <img src="{num_meta['url']}" referrerpolicy="no-referrer" data-hl-fixed="1" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{num_meta['data_ratio']}" data-w="{num_meta['data_w']}" _width="100%">
      </section>
    </section>"""
    else:
        badge_html = f"""    <section style="margin-bottom: 8px; font-size: 24px; color: {NAVY}; box-sizing: border-box;"><strong>{esc(num_raw)}.</strong></section>"""
    return f"""  <section {data_attrs} style="margin-top: 20px; margin-bottom: 8px; padding: 0px 2px; box-sizing: border-box;">
{badge_html}
    <p data-hl-sec-title="1" style="white-space: normal; margin: 0px; padding: 0px; line-height: 2; font-size: 20px; letter-spacing: 0.5px; color: {NAVY}; font-weight: 700; box-sizing: border-box;">{title}</p>
  </section>"""


def render_quote_box(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    lead = block.get("lead", "")
    text = block.get("text", "")
    kicker = block.get("kicker", "")

    if mode == "editorial":
        kicker_html = (
            f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 11px; letter-spacing: 0.14em; color: {NAVY}; font-weight: 700; box-sizing: border-box;">{esc(kicker)}</p>'
            if kicker
            else ""
        )
        lead_html = (
            f'<strong style="color: {NAVY}; box-sizing: border-box;">{render_inline_markup(lead, ctx, mode)}</strong>'
            if lead
            else ""
        )
        inner = f"""    <section style="border-left: 3px solid {ED['gold']}; background-color: {ED['parchment']}; padding: 14px 16px; box-sizing: border-box;">
      {kicker_html}
      <p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.8; letter-spacing: 0.025em; color: {INK}; text-align: justify; box-sizing: border-box;">{lead_html}{render_inline_markup(text, ctx, mode)}</p>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="4px", pad_bottom="18px")

    tone = resolve_tone(block.get("tone"), ctx, fallback="cream")
    lead_html = (
        f'<strong style="color: {NAVY}; box-sizing: border-box;">{render_inline_markup(lead, ctx, mode)}</strong> '
        if lead
        else ""
    )
    return f"""  <section data-hl-card="1" style="margin: 14px 2px 18px; background-color: {tone['bg']}; border: 1px solid {tone['border']}; border-left: 4px solid {tone['accent']}; border-radius: 4px; padding: 14px 16px; box-sizing: border-box;">
    <p style="white-space: normal; margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: {INK}; text-align: justify; box-sizing: border-box;">{lead_html}{render_inline_markup(text, ctx, mode)}</p>
  </section>"""


def render_label_card(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    label_raw = block.get("label", "")
    text = render_inline_markup(block.get("text", ""), ctx, mode)

    if mode == "editorial":
        inner = f"""    <section style="border: 1px solid {ED['border']}; border-top: 3px solid {ED['navy']}; background-color: {ED['white']}; border-radius: 4px; padding: 16px 18px; box-sizing: border-box;">
      <p style="margin: 0px 0px 8px; padding: 0px; font-size: 12px; letter-spacing: 0.12em; color: {NAVY}; font-weight: 700; box-sizing: border-box;">{esc(label_raw)}</p>
      <p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.85; letter-spacing: 0.025em; color: {INK}; text-align: justify; box-sizing: border-box;">{text}</p>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="6px", pad_bottom="18px")

    tone = resolve_tone(block.get("tone"), ctx, fallback="peach")
    return f"""  <section data-hl-card="1" style="margin: 16px 2px 18px; box-sizing: border-box;">
    <section style="padding: 0px 14px; margin-bottom: -11px; position: relative; z-index: 1; box-sizing: border-box;">
      <span style="display: inline-block; padding: 2px 11px; border-radius: 4px; font-size: 13px; background-color: #ffffff; border: 1px solid {tone['border']}; color: {NAVY}; font-weight: 700; box-sizing: border-box;">{esc(label_raw)}</span>
    </section>
    <section style="border: 1px solid {tone['border']}; padding: 18px 15px 13px; background-color: {tone['bg']}; border-radius: 6px; box-sizing: border-box;">
      <p style="white-space: normal; margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: {INK}; text-align: justify; box-sizing: border-box;">{text}</p>
    </section>
  </section>"""


def render_source_note(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    """Quiet, inline evidence links; not a photo credit or part of the fixed ending."""
    links = []
    for item in block["items"]:
        label = item["label"].strip()
        url = item["url"]
        parsed = urlsplit(url)
        if not label or parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or re.search(r"\s", url):
            raise ValueError(f"Invalid source_note entry: {label!r}")
        safe_url = html.escape(url, quote=True)
        links.append(
            f'<p style="margin: 2px 0px; padding: 0px; box-sizing: border-box;">'
            f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer" style="color: {NAVY}; text-decoration: underline;">{esc(label)}</a></p>'
        )
    if not links:
        raise ValueError("source_note must contain at least one source")
    note = (
        f'<section data-hl-source-note="1" style="margin: 4px 0px 12px; padding: 8px 10px; '
        f'border-top: 1px solid #DEDDD7; font-size: 13px; line-height: 1.55; '
        f'color: {NAVY}; text-align: left; overflow-wrap: anywhere; box-sizing: border-box;">'
        f'<strong style="font-size: 12px; color: {NAVY};">资料来源</strong>{"".join(links)}</section>'
    )
    return _wrap_ed_pad(note) if mode == "editorial" else note


def render_comparison_table(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    col_a = block.get("col_a", "路径 A")
    col_b = block.get("col_b", "路径 B")
    rows = block.get("rows", [])

    if mode == "editorial":
        tr_html = []
        for idx, row in enumerate(rows):
            padded = list(row) + ["", "", ""]
            dim, a_val, b_val = str(padded[0]), str(padded[1]), str(padded[2])
            bg = ED["white"] if idx % 2 == 0 else ED["parchment"]
            tr_html.append(
                f'      <tr style="background-color: {bg}; box-sizing: border-box;">'
                f'<td style="padding: 10px 8px; border-bottom: 1px solid {ED["border"]}; font-size: 13px; font-weight: 700; color: {NAVY}; vertical-align: top; width: 22%; box-sizing: border-box;">{esc(dim)}</td>'
                f'<td style="padding: 10px 8px; border-bottom: 1px solid {ED["border"]}; font-size: 13px; line-height: 1.6; color: {INK}; vertical-align: top; width: 39%; box-sizing: border-box;">{render_inline_markup(a_val, ctx, mode, use_serif_nums=False)}</td>'
                f'<td style="padding: 10px 8px; border-bottom: 1px solid {ED["border"]}; font-size: 13px; line-height: 1.6; color: {INK}; vertical-align: top; width: 39%; box-sizing: border-box;">{render_inline_markup(b_val, ctx, mode, use_serif_nums=False)}</td>'
                f"</tr>"
            )
        rows_joined = "\n".join(tr_html)
        heading_html = (
            f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 14px; font-weight: 700; color: {NAVY}; letter-spacing: 0.04em; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading
            else ""
        )
        inner = f"""    {heading_html}
    <table style="width: 100%; border-collapse: collapse; border: 1px solid {ED['border']}; border-top: 2px solid {ED['navy']}; box-sizing: border-box;">
      <tr style="background-color: {ED['panel']}; box-sizing: border-box;">
        <th style="padding: 9px 8px; font-size: 12px; font-weight: 600; color: {NAVY}; text-align: left; letter-spacing: 0.06em; box-sizing: border-box;">维度</th>
        <th style="padding: 9px 8px; font-size: 12px; font-weight: 600; color: {NAVY}; text-align: left; box-sizing: border-box;">{esc(col_a)}</th>
        <th style="padding: 9px 8px; font-size: 12px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{esc(col_b)}</th>
      </tr>
{rows_joined}
    </table>"""
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="20px")

    t = ctx["theme"]
    tone = resolve_tone(block.get("tone"), ctx, fallback="cream")
    head_color = t["primary"]
    tr_html = []
    for idx, row in enumerate(rows):
        padded = list(row) + ["", "", ""]
        dim, a_val, b_val = str(padded[0]), str(padded[1]), str(padded[2])
        bg = "#ffffff" if idx % 2 == 0 else tone["bg"]
        tr_html.append(
            f'      <tr style="background-color: {bg}; box-sizing: border-box;">'
            f'<td data-hl-t="fg" style="padding: 9px 6px; border: 1px solid {tone["border"]}; font-size: 13px; font-weight: 700; color: {NAVY}; vertical-align: top; width: 25%; line-height: 1.6; box-sizing: border-box;">{esc(dim)}</td>'
            f'<td style="padding: 9px 6px; border: 1px solid {tone["border"]}; font-size: 13px; line-height: 1.65; color: {INK}; vertical-align: top; width: 37.5%; box-sizing: border-box;">{render_inline_markup(a_val, ctx, mode)}</td>'
            f'<td style="padding: 9px 6px; border: 1px solid {tone["border"]}; font-size: 13px; line-height: 1.65; color: {INK}; vertical-align: top; width: 37.5%; box-sizing: border-box;">{render_inline_markup(b_val, ctx, mode)}</td>'
            f"</tr>"
        )
    rows_joined = "\n".join(tr_html)
    heading_html = (
        f'<p data-hl-t="fg" style="margin: 0px 0px 8px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; line-height: 1.8; box-sizing: border-box;">{esc(heading)}</p>'
        if heading
        else ""
    )
    return f"""  <section data-hl-card="1" style="letter-spacing: 0.3px; line-height: 1.75; padding: 0px 2px; margin: 12px 0px 18px; box-sizing: border-box;">
    {heading_html}
    <table style="width: 100%; border-collapse: collapse; border: 1px solid {tone['border']}; box-sizing: border-box;">
      <tr data-hl-t="bg" style="background-color: {tone['head_bg']}; box-sizing: border-box;">
        <th style="padding: 8px 6px; font-size: 12.5px; font-weight: 700; color: {NAVY}; text-align: left; border: 1px solid {head_color}; width: 25%; box-sizing: border-box;">类别</th>
        <th style="padding: 8px 6px; font-size: 12.5px; font-weight: 700; color: {NAVY}; text-align: left; border: 1px solid {head_color}; width: 37.5%; box-sizing: border-box;">{esc(col_a)}</th>
        <th style="padding: 8px 6px; font-size: 12.5px; font-weight: 700; color: {NAVY}; text-align: left; border: 1px solid {head_color}; width: 37.5%; box-sizing: border-box;">{esc(col_b)}</th>
      </tr>
{rows_joined}
    </table>
  </section>"""


def render_image(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    src = block.get("src", "").strip()
    source_label = block.get("caption", "图片来源：Wikimedia Commons 免版权实拍")

    if mode == "editorial":
        if not src:
            placeholder = esc(block.get("placeholder", "点击此处上传或选择免版权实拍配图"))
            img_html = (
                f'<section style="width: 100%; padding: 44px 18px; background-color: {ED["parchment"]}; '
                f'border: 1px solid {ED["border"]}; border-radius: 4px; color: {INK}; '
                f'font-size: 13px; line-height: 1.7; text-align: center; box-sizing: border-box;">'
                f'<span style="display: block; font-size: 11px; letter-spacing: 0.14em; color: {NAVY}; margin-bottom: 6px; font-family: {FONT_SERIF};">IMAGE SLOT</span>'
                f"{placeholder}</section>"
            )
        else:
            img_html = (
                f'<img src="{html.escape(src, quote=True)}" referrerpolicy="no-referrer" data-hl-img="1" '
                f'style="vertical-align: middle; max-width: 100%; width: 100%; border-radius: 4px; box-sizing: border-box;" _width="100%">'
            )
        inner = f"""    <section style="text-align: center; margin-bottom: 10px; line-height: 0; box-sizing: border-box;">{img_html}</section>
    <p data-hl-cap="1" style="margin: 0px; padding: 0px; text-align: left; font-size: 12px; color: #8A8A8A; letter-spacing: 0px; line-height: 1.6; font-weight: 400; box-sizing: border-box;">{esc(source_label)}</p>"""
        return f'  <section data-hl-img-wrap="1" style="padding: 6px 22px 20px; box-sizing: border-box;">\n{inner}\n  </section>'

    if not src:
        placeholder = esc(block.get("placeholder", "点击上传或从免版权图库选择配图"))
        inner = (
            f'<section style="width: 100%; padding: 48px 16px; background-color: #f8f6f2; '
            f'border: 1px dashed #c8c0b4; color: {NAVY}; '
            f'font-size: 14px; text-align: center; box-sizing: border-box;">'
            f"[配图占位] {placeholder}</section>"
        )
    else:
        inner = (
            f'<img src="{html.escape(src, quote=True)}" referrerpolicy="no-referrer" data-hl-img="1" '
            f'style="vertical-align: middle; max-width: 100%; width: 100%; border-radius: 4px; box-sizing: border-box;" _width="100%">'
        )
    return f"""  <section data-hl-img-wrap="1" style="margin: 12px 0px 16px; box-sizing: border-box;">
    <section style="text-align: center; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
      <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
        {inner}
      </section>
    </section>
    <section style="text-align: left; font-size: 12px; color: #8A8A8A; letter-spacing: 0px; line-height: 1.6; font-weight: 400; box-sizing: border-box;">
      <p data-hl-cap="1" style="margin: 0px; padding: 0px; text-align: left; font-size: 12px; color: #8A8A8A; letter-spacing: 0px; line-height: 1.6; font-weight: 400; box-sizing: border-box;">{esc(source_label)}</p>
    </section>
  </section>"""


def render_roadmap(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    heading = render_inline_markup(block.get("heading", "三步倒推核查清单"), ctx, mode, use_serif_nums=False)
    steps = block.get("steps", [])

    if mode == "editorial":
        rows = []
        for idx, step in enumerate(steps, start=1):
            label = esc(step.get("label", ""))
            desc = render_inline_markup(step.get("desc", ""), ctx, mode)
            rows.append(f"""    <section style="display: flex; flex-flow: row; align-items: flex-start; margin: 0px 0px 14px; box-sizing: border-box;">
      <section style="flex: 0 0 22px; margin-top: 4px; width: 22px; height: 22px; background-color: {ED['panel']}; color: {NAVY}; font-size: 12px; font-family: {FONT_SERIF}; text-align: center; line-height: 22px; font-weight: 700; box-sizing: border-box;">{idx}</section>
      <section style="flex: 1 1 0%; padding: 0px 0px 0px 12px; box-sizing: border-box;">
        <p style="margin: 0px 0px 3px; padding: 0px; font-size: 15px; font-weight: 700; color: {NAVY}; line-height: 1.5; text-align: left; box-sizing: border-box;">{label}</p>
        <p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.8; letter-spacing: 0.02em; color: {INK}; text-align: justify; box-sizing: border-box;">{desc}</p>
      </section>
    </section>""")
        rows_joined = "\n".join(rows)
        inner = f"""    <section style="background-color: {ED['parchment']}; border: 1px solid {ED['border']}; border-radius: 4px; padding: 18px 16px 6px; box-sizing: border-box;">
      <p style="margin: 0px 0px 14px; padding: 0px 0px 8px; border-bottom: 1px solid {ED['border']}; font-size: 15px; font-weight: 700; color: {NAVY}; letter-spacing: 0.04em; text-align: left; box-sizing: border-box;">{heading}</p>
{rows_joined}
    </section>"""
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    tone = resolve_tone(block.get("tone"), ctx, fallback="amber")
    rows = []
    for idx, step in enumerate(steps, start=1):
        label = esc(step.get("label", ""))
        desc = render_inline_markup(step.get("desc", ""), ctx, mode)
        is_last = idx == len(steps)
        line_seg = (
            ""
            if is_last
            else f'<section style="flex: 1 1 auto; width: 2px; background-color: {tone["border"]}; min-height: 18px; box-sizing: border-box;"></section>'
        )
        rows.append(f"""    <section style="display: flex; flex-flow: row; align-items: stretch; margin: 0px; box-sizing: border-box;">
      <section style="flex: 0 0 28px; display: flex; flex-direction: column; align-items: center; box-sizing: border-box;">
        <section data-hl-t="bg" style="width: 24px; height: 24px; line-height: 24px; text-align: center; background-color: {tone['head_bg']}; color: {NAVY}; border-radius: 50%; font-size: 12px; font-weight: 700; box-sizing: border-box;">{idx}</section>
        {line_seg}
      </section>
      <section style="flex: 1 1 0%; padding: 0px 0px {0 if is_last else 14}px 10px; box-sizing: border-box;">
        <section style="margin-bottom: 4px; box-sizing: border-box;">
          <span style="display: inline-block; background-color: {tone['head_bg']}; color: {NAVY}; padding: 2px 10px; border-radius: 11px; font-size: 13px; font-weight: 700; box-sizing: border-box;">{label}</span>
        </section>
        <p style="margin: 0px; padding: 0px; letter-spacing: 0.5px; line-height: 2; font-size: 16px; color: {INK}; text-align: justify; box-sizing: border-box;">{desc}</p>
      </section>
    </section>""")
    body = "\n".join(rows)
    return f"""  <section data-hl-card="1" style="margin: 14px 2px 18px; padding: 16px 14px; background-color: {tone['bg']}; border: 1px solid {tone['border']}; border-radius: 6px; box-sizing: border-box;">
    <p data-hl-t="fg" style="margin: 0px 0px 12px; padding: 0px 0px 8px; border-bottom: 1px dashed {tone['border']}; font-size: 15.5px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; box-sizing: border-box;">{heading}</p>
{body}
  </section>"""


def render_summary_card(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    label = block.get("label", "写在最后")
    items = block.get("items", [])
    if mode == "editorial":
        rows = "\n".join(
            f"""      <section data-hl-list-row="1" style="display: flex; flex-flow: row; align-items: flex-start; margin: 0px 0px 10px; box-sizing: border-box;">
        <span style="flex: 0 0 18px; color: {NAVY}; font-size: 14px; line-height: 1.8; box-sizing: border-box;">▸</span>
        <section style="flex: 1 1 0%; min-width: 0; box-sizing: border-box;"><p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.8; letter-spacing: 0.025em; color: {INK}; text-align: justify; box-sizing: border-box;">{render_inline_markup(it, ctx, mode)}</p></section>
      </section>"""
            for it in items
        )
        inner = f"""    <section style="border: 1px solid {ED['border']}; border-top: 3px solid {ED['gold']}; background-color: {ED['white']}; border-radius: 4px; padding: 18px 18px 8px; box-sizing: border-box;">
      <p style="margin: 0px 0px 12px; padding: 0px; font-size: 13px; letter-spacing: 0.1em; color: {NAVY}; font-weight: 700; box-sizing: border-box;">{esc(label)}</p>
{rows}
    </section>"""
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")
    return render_bullets({"items": items, "tone": block.get("tone", "cream")}, ctx, mode)


def render_closing_quote(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    text = block.get("text", "")
    if mode == "editorial":
        inner = f"""    <section style="border-top: 1px solid {ED['border']}; padding-top: 18px; text-align: center; box-sizing: border-box;">
      <p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.85; color: {NAVY}; letter-spacing: 0.04em; text-align: center; box-sizing: border-box;">{render_inline_markup(text, ctx, mode, use_serif_nums=False)}</p>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="10px", pad_bottom="10px")
    return render_cta_line({"text": text}, ctx, mode)


def render_cta_line(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    cfg = ctx["cfg"]
    raw_txt = block.get("text", cfg["fixed_texts"]["cta_line"])
    text = raw_txt.rstrip("~～")
    if mode == "editorial":
        inner = f"""    <section style="text-align: center; border-top: 1px solid {ED['border']}; padding-top: 16px; box-sizing: border-box;">
      <p style="margin: 0px; padding: 0px; font-size: 14px; color: {NAVY}; letter-spacing: 0.08em; line-height: 1.7; text-align: center; box-sizing: border-box;">{esc(text)}</p>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="12px", pad_bottom="8px").replace("<section ", '<section data-hl-cta="1" ', 1)

    t = ctx["theme"]
    cstyle = block.get("style") or ctx.get("cta_style", "wavy_line")
    if cstyle == "warm_pill":
        return f"""  <section data-hl-cta="1" style="text-align: center; margin: 18px 2px 16px; box-sizing: border-box;">
    <span data-hl-card="1" style="display: inline-block; padding: 7px 20px; border-radius: 999px; background-color: {t['warm']}; border: 1px solid {t['border']}; color: {NAVY}; font-size: 15.5px; font-weight: 700; letter-spacing: 0.5px; box-sizing: border-box;">{render_inline_markup(text, ctx, mode)}</span>
  </section>"""
    if cstyle == "framed_card":
        return f"""  <section data-hl-cta="1" data-hl-card="1" style="text-align: center; margin: 18px 2px 16px; padding: 10px 14px; background-color: {t['soft']}; border-top: 2px solid {t['primary']}; border-bottom: 1px solid {t['border']}; box-sizing: border-box;">
    <p data-hl-t="fg" style="margin: 0px; padding: 0px; font-size: 16px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; box-sizing: border-box;">{render_inline_markup(text, ctx, mode)}</p>
  </section>"""
    return f"""  <section data-hl-cta="1" style="text-align: center; font-size: 17px; color: {NAVY}; margin: 20px 0px 16px; box-sizing: border-box;">
    <p data-hl-t="fg" style="margin: 0px; padding: 0px; color: {NAVY}; box-sizing: border-box;"><span style="border-bottom: 2px solid {t['accent']}; padding-bottom: 2px; box-sizing: border-box;"><strong style="box-sizing: border-box;">{render_inline_markup(text, ctx, mode)}</strong></span></p>
  </section>"""


def render_stat_cards(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    theme_variant = block.get("theme", "light")
    items = block.get("items", [])
    if not items:
        return ""

    # Let the three columns shrink evenly, even for long currency values.
    card_fit = "flex: 1 1 0%; min-width: 0; overflow-wrap: anywhere;"
    # Keep long ranges (75%–77%) together and all values in a row the same size.
    compact = any("–" in str(it.get("value", "")) and len(str(it["value"])) >= 7 for it in items)
    value_size = 15 if compact else (19 if mode == "editorial" else 17)
    if mode == "editorial":
        cards = []
        for it in items:
            val = esc(str(it.get("value", "")))
            tracking = "-0.4px" if len(str(it.get("value", ""))) >= 7 else "0px"
            lbl = esc(str(it.get("label", "")))
            note = esc(str(it.get("note", "")))
            is_featured = theme_variant in ("navy", "dark")
            note_html = (
                f'<p style="margin: 4px 0px 0px; padding: 0px; font-size: 11px; line-height: 1.45; '
                f'color: {INK}; text-align: center; box-sizing: border-box;">{note}</p>'
                if note
                else ""
            )
            if is_featured:
                cards.append(
                    f'<section style="{card_fit} background-color: {ED["panel"]}; border-top: 2px solid {ED["gold"]}; '
                    f'border-radius: 4px; padding: 12px 3px; text-align: center; box-sizing: border-box;">'
                    f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: {value_size}px; font-weight: 700; color: {NAVY}; '
                    f'font-family: {FONT_SERIF}; letter-spacing: {tracking}; line-height: 1.2; text-align: center; box-sizing: border-box;">{val}</p>'
                    f'<p style="margin: 0px; padding: 0px; font-size: 12px; font-weight: 600; color: {INK}; '
                    f'line-height: 1.45; text-align: center; box-sizing: border-box;">{lbl}</p>{note_html}</section>'
                )
            else:
                cards.append(
                    f'<section style="{card_fit} background-color: {ED["parchment"]}; border: 1px solid {ED["border"]}; '
                    f'border-top: 3px solid {ED["navy"]}; border-radius: 4px; padding: 12px 3px; text-align: center; box-sizing: border-box;">'
                    f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: {value_size}px; font-weight: 700; color: {NAVY}; '
                    f'font-family: {FONT_SERIF}; letter-spacing: {tracking}; line-height: 1.2; text-align: center; box-sizing: border-box;">{val}</p>'
                    f'<p style="margin: 0px; padding: 0px; font-size: 12px; font-weight: 700; color: {INK}; '
                    f'line-height: 1.45; text-align: center; box-sizing: border-box;">{lbl}</p>{note_html}</section>'
                )
        hdr = (
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; font-weight: 700; color: {NAVY}; '
            f'letter-spacing: 0.05em; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading
            else ""
        )
        inner = f'{hdr}<section style="display: flex; flex-flow: row; gap: 8px; align-items: stretch; box-sizing: border-box;">{"".join(cards)}</section>'
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    fallback_tone = "theme_dark" if theme_variant in ("navy", "dark") else "amber"
    base_tone = resolve_tone(block.get("tone"), ctx, fallback=fallback_tone)
    item_tones = block.get("item_tones") or []
    cards = []
    for idx, it in enumerate(items):
        tn = resolve_tone(item_tones[idx], ctx, fallback=fallback_tone) if idx < len(item_tones) else base_tone
        val = esc(str(it.get("value", "")))
        lbl = esc(str(it.get("label", "")))
        note = esc(str(it.get("note", "")))
        note_html = (
            f'<p style="margin: 4px 0px 0px; padding: 0px; font-size: 10.5px; line-height: 1.4; color: {INK}; text-align: center; box-sizing: border-box;">{note}</p>'
            if note
            else ""
        )
        cards.append(
            f'<section data-hl-card="1" style="{card_fit} background-color: {tn["bg"]}; border: 1px solid {tn["border"]}; '
            f'border-top: 3px solid {tn["accent"]}; border-radius: 5px; padding: 12px 4px; text-align: center; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: {value_size}px; font-weight: 700; color: {NAVY}; line-height: 1.25; text-align: center; box-sizing: border-box;">{val}</p>'
            f'<p style="margin: 0px; padding: 0px; font-size: 11.5px; font-weight: 700; color: {INK}; line-height: 1.4; text-align: center; box-sizing: border-box;">{lbl}</p>{note_html}</section>'
        )
    hdr = (
        f'<p data-hl-t="fg" style="margin: 0px 0px 8px; padding: 0px; font-size: 15px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; line-height: 1.8; box-sizing: border-box;">{esc(heading)}</p>'
        if heading
        else ""
    )
    return f"""  <section style="margin: 12px 2px 18px; box-sizing: border-box;">
    {hdr}<section style="display: flex; flex-flow: row; gap: 8px; align-items: stretch; box-sizing: border-box;">{"".join(cards)}</section>
  </section>"""


def render_versus_box(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    left_title = esc(block.get("left_title", "常见误区"))
    right_title = esc(block.get("right_title", "更稳走法"))
    left_items = block.get("left_items", [])
    right_items = block.get("right_items", [])

    if mode == "editorial":
        l_rows = "".join(
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; line-height: 1.7; color: {INK}; text-align: left; box-sizing: border-box;">· {render_inline_markup(x, ctx, mode, use_serif_nums=False)}</p>'
            for x in left_items
        )
        r_rows = "".join(
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; line-height: 1.7; color: {INK}; text-align: left; box-sizing: border-box;">▸ {render_inline_markup(x, ctx, mode, use_serif_nums=False)}</p>'
            for x in right_items
        )
        hdr = (
            f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 14px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading
            else ""
        )
        inner = (
            f'{hdr}<section style="display: flex; flex-flow: row; gap: 10px; align-items: stretch; box-sizing: border-box;">'
            f'<section style="flex: 1 1 0%; background-color: #F3F2EE; border-top: 3px solid {ED["stone"]}; border-radius: 0px 0px 4px 4px; padding: 12px 10px 6px; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{left_title}</p>{l_rows}</section>'
            f'<section style="flex: 1 1 0%; background-color: {ED["parchment"]}; border: 1px solid {ED["border"]}; border-top: 3px solid {ED["navy"]}; border-radius: 0px 0px 4px 4px; padding: 12px 10px 6px; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{right_title}</p>{r_rows}</section></section>'
        )
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    l_tone = resolve_tone(block.get("left_tone"), ctx, fallback="sand")
    r_tone = resolve_tone(block.get("tone") or block.get("right_tone"), ctx, fallback="mint")
    l_rows = "".join(
        f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13.5px; line-height: 1.75; color: {INK}; text-align: left; box-sizing: border-box;">· {render_inline_markup(x, ctx, mode)}</p>'
        for x in left_items
    )
    r_rows = "".join(
        f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13.5px; line-height: 1.75; color: {INK}; text-align: left; box-sizing: border-box;">▸ {render_inline_markup(x, ctx, mode)}</p>'
        for x in right_items
    )
    hdr = (
        f'<p data-hl-t="fg" style="margin: 0px 0px 8px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; line-height: 1.8; box-sizing: border-box;">{esc(heading)}</p>'
        if heading
        else ""
    )
    return f"""  <section style="margin: 14px 2px 18px; box-sizing: border-box;">
    {hdr}<section style="display: flex; flex-flow: row; gap: 8px; align-items: stretch; box-sizing: border-box;">
      <section data-hl-card="1" style="flex: 1 1 0%; background-color: {l_tone['bg']}; border: 1px solid {l_tone['border']}; border-top: 3px solid {l_tone['accent']}; border-radius: 0px 0px 6px 6px; padding: 12px 10px 6px; box-sizing: border-box;">
        <p style="margin: 0px 0px 8px; padding: 0px; font-size: 14px; font-weight: 700; color: {NAVY}; box-sizing: border-box;">{left_title}</p>
        {l_rows}
      </section>
      <section data-hl-card="1" style="flex: 1 1 0%; background-color: {r_tone['bg']}; border: 1px solid {r_tone['border']}; border-top: 3px solid {r_tone['accent']}; border-radius: 0px 0px 6px 6px; padding: 12px 10px 6px; box-sizing: border-box;">
        <p style="margin: 0px 0px 8px; padding: 0px; font-size: 14px; font-weight: 700; color: {NAVY}; box-sizing: border-box;">{right_title}</p>
        {r_rows}
      </section>
    </section>
  </section>"""


def render_qa_list(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        cards = []
        for idx, it in enumerate(items, 1):
            q = esc(it.get("q", ""))
            a = render_inline_markup(it.get("a", ""), ctx, mode)
            cards.append(
                f'<section style="margin: 0px 0px 12px; border: 1px solid {ED["border"]}; border-radius: 4px; overflow: hidden; box-sizing: border-box;">'
                f'<section style="background-color: {ED["panel"]}; padding: 9px 14px; box-sizing: border-box;">'
                f'<p style="margin: 0px; padding: 0px; font-size: 14px; font-weight: 700; color: {NAVY}; line-height: 1.55; text-align: left; box-sizing: border-box;">'
                f'<span style="color: {NAVY}; font-family: {FONT_SERIF}; margin-right: 6px;">Q{idx}.</span>{q}</p></section>'
                f'<section style="background-color: {ED["parchment"]}; padding: 12px 14px; box-sizing: border-box;">'
                f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.85; color: {INK}; text-align: justify; box-sizing: border-box;">{a}</p></section></section>'
            )
        hdr = (
            f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 14px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading
            else ""
        )
        return _wrap_ed_pad(hdr + "".join(cards), pad_top="8px", pad_bottom="14px")

    tone = resolve_tone(block.get("tone"), ctx, fallback="cream")
    cards = []
    for idx, it in enumerate(items, 1):
        q = esc(it.get("q", ""))
        a = render_inline_markup(it.get("a", ""), ctx, mode)
        cards.append(
            f'<section data-hl-card="1" style="margin: 0px 0px 13px; border: 1px solid {tone["border"]}; border-radius: 6px; overflow: hidden; box-sizing: border-box;">'
            f'<section style="background-color: {tone["head_bg"]}; border-bottom: 1px solid {tone["border"]}; padding: 9px 14px; box-sizing: border-box;">'
            f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; font-weight: 700; color: {NAVY}; line-height: 1.55; box-sizing: border-box;">'
            f'<span style="display: inline-block; background-color: #FFFFFF; color: {NAVY}; font-size: 11px; padding: 1px 6px; border-radius: 3px; margin-right: 7px; vertical-align: middle;">Q{idx}</span>{q}</p></section>'
            f'<section style="background-color: {tone["bg"]}; padding: 12px 14px; box-sizing: border-box;">'
            f'<p style="margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: {INK}; text-align: justify; box-sizing: border-box;">{a}</p></section></section>'
        )
    hdr = (
        f'<p data-hl-t="fg" style="margin: 0px 0px 10px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; box-sizing: border-box;">{esc(heading)}</p>'
        if heading
        else ""
    )
    return f"""  <section style="margin: 14px 2px 12px; box-sizing: border-box;">
    {hdr}{"".join(cards)}
  </section>"""


def render_timeline_steps(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        rows = []
        for idx, it in enumerate(items):
            t_str = expand_dynamic_time(esc(it.get("time", "")))
            title = expand_dynamic_time(esc(it.get("title", "")))
            desc = render_inline_markup(it.get("desc", ""), ctx, mode)
            mb = "0px" if idx == len(items) - 1 else "14px"
            rows.append(
                f'<section style="margin: 0px 0px {mb}; padding-left: 14px; border-left: 2px solid {ED["gold"]}; box-sizing: border-box;">'
                f'<p style="margin: 0px 0px 3px; padding: 0px; font-size: 11px; font-weight: 700; letter-spacing: 0.1em; color: {NAVY}; text-align: left; box-sizing: border-box;">{t_str}</p>'
                f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 15px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{title}</p>'
                f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.8; color: {INK}; text-align: justify; box-sizing: border-box;">{desc}</p></section>'
            )
        hdr = (
            f'<p style="margin: 0px 0px 12px; padding: 0px; font-size: 15px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading
            else ""
        )
        inner = f'<section style="background-color: {ED["parchment"]}; border: 1px solid {ED["border"]}; border-radius: 4px; padding: 16px 16px; box-sizing: border-box;">{hdr}{"".join(rows)}</section>'
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    tone = resolve_tone(block.get("tone"), ctx, fallback="cream")
    rows = []
    for idx, it in enumerate(items):
        t_str = expand_dynamic_time(esc(it.get("time", "")))
        title = expand_dynamic_time(esc(it.get("title", "")))
        desc = render_inline_markup(it.get("desc", ""), ctx, mode)
        mb = "0px" if idx == len(items) - 1 else "12px"
        rows.append(
            f'<section data-hl-card="1" style="margin: 0px 0px {mb}; padding: 12px 14px; background-color: {tone["bg"]}; border: 1px solid {tone["border"]}; border-left: 4px solid {tone["accent"]}; border-radius: 0px 6px 6px 0px; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 5px; padding: 0px; line-height: 1.4; box-sizing: border-box;">'
            f'<span style="display: inline-block; background-color: {tone["head_bg"]}; color: {NAVY}; font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 3px; letter-spacing: 0.3px;">{t_str}</span></p>'
            f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 15px; font-weight: 700; line-height: 1.5; color: {NAVY}; box-sizing: border-box;">{title}</p>'
            f'<p style="margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: {INK}; text-align: justify; box-sizing: border-box;">{desc}</p></section>'
        )
    hdr = (
        f'<p data-hl-t="fg" style="margin: 0px 0px 10px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; box-sizing: border-box;">{esc(heading)}</p>'
        if heading
        else ""
    )
    return f"""  <section style="margin: 14px 2px 18px; box-sizing: border-box;">
    {hdr}{"".join(rows)}
  </section>"""


def render_numbered_cards(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        cards = []
        for idx, it in enumerate(items, 1):
            num = esc(str(it.get("num") or f"{idx:02d}"))
            title = esc(it.get("title", ""))
            desc = render_inline_markup(it.get("desc", ""), ctx, mode)
            cards.append(
                f'<section style="display: flex; flex-flow: row; align-items: flex-start; gap: 12px; margin: 0px 0px 10px; padding: 12px 14px; background-color: {ED["parchment"]}; border: 1px solid {ED["border"]}; border-left: 3px solid {ED["navy"]}; border-radius: 3px; box-sizing: border-box;">'
                f'<span style="flex: 0 0 26px; font-family: {FONT_SERIF}; font-size: 18px; font-weight: 700; color: {NAVY}; line-height: 1.35;">{num}</span>'
                f'<section style="flex: 1 1 0%; box-sizing: border-box;">'
                f'<p style="margin: 0px 0px 3px; padding: 0px; font-size: 15px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{title}</p>'
                f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.8; color: {INK}; text-align: justify; box-sizing: border-box;">{desc}</p></section></section>'
            )
        hdr = (
            f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 14px; font-weight: 700; color: {NAVY}; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading
            else ""
        )
        return _wrap_ed_pad(hdr + "".join(cards), pad_top="6px", pad_bottom="14px")

    tone = resolve_tone(block.get("tone"), ctx, fallback="cream")
    item_tones = block.get("item_tones") or []
    cards = []
    for idx, it in enumerate(items, 1):
        tn = resolve_tone(item_tones[idx - 1], ctx, fallback="cream") if idx - 1 < len(item_tones) else tone
        num = esc(str(it.get("num") or f"{idx:02d}"))
        title = esc(it.get("title", ""))
        desc = render_inline_markup(it.get("desc", ""), ctx, mode)
        cards.append(
            f'<section data-hl-card="1" style="display: flex; flex-flow: row; align-items: flex-start; gap: 11px; margin: 0px 0px 10px; padding: 12px 14px; background-color: {tn["bg"]}; border: 1px solid {tn["border"]}; border-left: 4px solid {tn["accent"]}; border-radius: 5px; box-sizing: border-box;">'
            f'<span style="flex: 0 0 28px; font-family: Georgia, serif; font-size: 18px; font-weight: 700; color: {NAVY}; line-height: 1.35;">{num}</span>'
            f'<section style="flex: 1 1 0%; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 15px; font-weight: 700; color: {NAVY}; line-height: 1.5; box-sizing: border-box;">{title}</p>'
            f'<p style="margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: {INK}; text-align: justify; box-sizing: border-box;">{desc}</p></section></section>'
        )
    hdr = (
        f'<p data-hl-t="fg" style="margin: 0px 0px 10px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; box-sizing: border-box;">{esc(heading)}</p>'
        if heading
        else ""
    )
    return f"""  <section style="margin: 12px 2px 16px; box-sizing: border-box;">
    {hdr}{"".join(cards)}
  </section>"""


def render_grid_cards(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    """2×2 双列四宫格多色卡片（打破长列表单调感）."""
    heading = block.get("heading", "")
    items = block.get("items", [])
    if not items:
        return ""
    if mode == "editorial" or len(items) % 2 != 0:
        return render_numbered_cards(block, ctx, mode)

    default_cycle = ["cream", "mint", "peach", "lavender"]
    item_tones = block.get("item_tones") or default_cycle
    rows_html = []
    for r_start in range(0, len(items), 2):
        pair = items[r_start : r_start + 2]
        cols = []
        for offset, it in enumerate(pair):
            idx = r_start + offset
            tn = resolve_tone(item_tones[idx % len(item_tones)], ctx, fallback="cream")
            tag = esc(str(it.get("tag") or f"0{idx + 1}"))
            title = esc(it.get("title", ""))
            desc = render_inline_markup(it.get("desc", ""), ctx, mode)
            cols.append(
                f'<section data-hl-card="1" style="flex: 1 1 0%; background-color: {tn["bg"]}; border: 1px solid {tn["border"]}; border-top: 3px solid {tn["accent"]}; border-radius: 6px; padding: 12px 11px; box-sizing: border-box;">'
                f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 11px; font-weight: 700; letter-spacing: 0.8px; color: {NAVY}; box-sizing: border-box;">{tag}</p>'
                f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 14.5px; font-weight: 700; line-height: 1.45; color: {NAVY}; box-sizing: border-box;">{title}</p>'
                f'<p style="margin: 0px; padding: 0px; font-size: 13px; line-height: 1.75; color: {INK}; text-align: left; box-sizing: border-box;">{desc}</p></section>'
            )
        rows_html.append(
            f'<section style="display: flex; flex-flow: row; gap: 8px; align-items: stretch; margin-bottom: 8px; box-sizing: border-box;">{"".join(cols)}</section>'
        )
    hdr = (
        f'<p data-hl-t="fg" style="margin: 0px 0px 10px; padding: 0px; font-size: 15.5px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; box-sizing: border-box;">{esc(heading)}</p>'
        if heading
        else ""
    )
    return f"""  <section style="margin: 14px 2px 16px; box-sizing: border-box;">
    {hdr}{"".join(rows_html)}
  </section>"""


def render_dark_callout(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    kicker = esc(block.get("kicker", ""))
    text_raw = block.get("text", "")

    if mode == "editorial":
        plain_clean = render_inline_markup(text_raw, ctx, mode, use_serif_nums=False)
        k_html = (
            f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 11px; letter-spacing: 0.16em; color: {NAVY}; font-weight: 700; text-align: left; box-sizing: border-box;">{kicker}</p>'
            if kicker
            else ""
        )
        inner = (
            f'<section style="background-color: {ED["panel"]}; padding: 18px 20px; border-radius: 4px; box-sizing: border-box;">'
            f'<section style="border-top: 1px solid {ED["gold"]}; border-bottom: 1px solid {ED["gold"]}; padding: 14px 2px; box-sizing: border-box;">'
            f'{k_html}<p style="margin: 0px; padding: 0px; font-size: 15.5px; line-height: 1.9; letter-spacing: 0.03em; color: {INK}; text-align: justify; box-sizing: border-box;">{plain_clean}</p>'
            f"</section></section>"
        )
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    tn = resolve_tone(block.get("tone"), ctx, fallback="theme_dark")
    k_html = (
        f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 12px; letter-spacing: 1.2px; color: {NAVY}; font-weight: 700; box-sizing: border-box;">{kicker}</p>'
        if kicker
        else ""
    )
    return f"""  <section data-hl-card="1" style="margin: 16px 2px 18px; background-color: {tn['bg']}; border: 1px solid {tn['border']}; padding: 16px 18px; border-radius: 6px; box-sizing: border-box;">
    <section style="border-left: 3px solid {tn['accent']}; padding-left: 12px; box-sizing: border-box;">
      {k_html}<p style="margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: {INK}; text-align: justify; box-sizing: border-box;">{render_inline_markup(text_raw, ctx, mode)}</p>
    </section>
  </section>"""


def render_checklist_box(block: dict[str, Any], ctx: dict[str, Any], mode: str) -> str:
    heading = esc(block.get("heading", "行动核查清单"))
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        rows = "".join(
            f'<section data-hl-list-row="1" style="display: flex; flex-flow: row; align-items: flex-start; gap: 8px; margin: 0px 0px 9px; box-sizing: border-box;">'
            f'<span style="flex: 0 0 14px; color: {NAVY}; font-size: 12px; line-height: 1.85;">■</span>'
            f'<section style="flex: 1 1 0%; min-width: 0; box-sizing: border-box;"><p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.8; color: {INK}; text-align: justify; box-sizing: border-box;">{render_inline_markup(x, ctx, mode)}</p></section></section>'
            for x in items
        )
        inner = (
            f'<section style="border: 1px solid {ED["border"]}; background-color: {ED["white"]}; border-radius: 4px; overflow: hidden; box-sizing: border-box;">'
            f'<section style="background-color: {ED["parchment"]}; border-bottom: 1px solid {ED["border"]}; padding: 9px 14px; box-sizing: border-box;">'
            f'<p style="margin: 0px; padding: 0px; font-size: 13px; font-weight: 700; color: {NAVY}; letter-spacing: 0.06em; text-align: left; box-sizing: border-box;">{heading}</p></section>'
            f'<section style="padding: 12px 14px 6px; box-sizing: border-box;">{rows}</section></section>'
        )
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    tone = resolve_tone(block.get("tone"), ctx, fallback="amber")
    rows = "".join(
        f'<section data-hl-list-row="1" style="display: flex; flex-flow: row; align-items: flex-start; gap: 8px; margin: 0px 0px 9px; box-sizing: border-box;">'
        f'<span style="flex: 0 0 15px; color: {NAVY}; font-size: 12px; line-height: 1.9;">■</span>'
        f'<section style="flex: 1 1 0%; min-width: 0; box-sizing: border-box;"><p style="margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: {INK}; text-align: justify; box-sizing: border-box;">{render_inline_markup(x, ctx, mode)}</p></section></section>'
        for x in items
    )
    return f"""  <section data-hl-card="1" style="margin: 14px 2px 18px; border: 1px solid {tone['border']}; border-radius: 6px; overflow: hidden; box-sizing: border-box;">
    <section style="background-color: {tone['head_bg']}; border-bottom: 1px solid {tone['border']}; padding: 9px 14px; box-sizing: border-box;">
      <p style="margin: 0px; padding: 0px; font-size: 14.5px; font-weight: 700; color: {NAVY}; letter-spacing: 0.5px; box-sizing: border-box;">{heading}</p>
    </section>
    <section style="padding: 12px 14px 6px; background-color: {tone['bg']}; box-sizing: border-box;">
      {rows}
    </section>
  </section>"""


def render_fixed_ending(ctx: dict[str, Any], mode: str) -> str:
    cfg = ctx["cfg"]
    assets = cfg["assets"]
    offer_hdr = assets["offer_header"]
    posters = assets["offer_posters"]
    p_meta = assets["offer_poster_meta"]
    arrow_url = assets["arrow_svg"]["url"]
    case_hdr = assets["case_header"]
    case_long = assets["case_card_long"]
    qr_long = assets["qr_footer_long"]
    texts = cfg["fixed_texts"]

    if mode == "editorial":
        slide_border = ED["border"]
        top_hint = (
            f"""  <section style="text-align: center; font-size: 12px; color: {NAVY}; letter-spacing: 0.1em; margin: 0px 0px 8px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;">← 左右滑动查看全部录取捷报 →</p>
  </section>\n"""
        )
        disclaimer = texts["disclaimer_refined"]
        lead_bridge = (
            f"""  <section style="text-align: center; padding: 14px 22px 6px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; font-size: 13px; color: {INK}; letter-spacing: 0.08em; box-sizing: border-box;">如希望结合孩子当前背景梳理四年路径，可参考以下录取案例并联系顾问</p>
  </section>\n"""
        )
    elif mode == "refined":
        slide_border = ctx["theme"]["primary"]
        top_hint = (
            f"""  <section style="text-align: center; font-size: 12px; color: {NAVY}; letter-spacing: 0.5px; margin: 0px 0px 6px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;">← 左右滑动查看全部录取院校 →</p>
  </section>\n"""
        )
        disclaimer = texts["disclaimer_refined"]
        lead_bridge = ""
    else:
        slide_border = ctx["theme"]["primary"]
        top_hint = ""
        disclaimer = texts["disclaimer_refined"]
        lead_bridge = ""

    slides_html = []
    for i, url in enumerate(posters):
        valign = "top" if (mode in ("refined", "editorial") or i > 0) else "middle"
        slides_html.append(
            f'<section style="flex: 0 0 10%; width: 10%; max-width: 10%; display: inline-block; position: static; vertical-align: {valign}; box-sizing: border-box;">'
            f'<section style="justify-content: flex-start; display: flex; flex-flow: row; position: static; box-sizing: border-box;">'
            f'<section style="display: inline-block; width: 100%; vertical-align: top; padding: 0px 8px; align-self: flex-start; flex: 0 0 auto; box-sizing: border-box;">'
            f'<section style="justify-content: flex-start; display: flex; flex-flow: row; position: static; box-sizing: border-box;">'
            f'<section style="display: inline-block; width: 100%; vertical-align: top; border-width: 1px; border-radius: 6px; border-style: solid; border-color: {slide_border}; overflow: hidden; padding: 2px; align-self: flex-start; flex: 0 0 auto; box-sizing: border-box;">'
            f'<section style="text-align: center; margin: 0px; line-height: 0; position: static; box-sizing: border-box;">'
            f'<section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; height: auto; border-width: 0px; border-radius: 4px; overflow: hidden; box-sizing: border-box;">'
            f'<img src="{url}" referrerpolicy="no-referrer" data-hl-fixed="1" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{p_meta["data_ratio"]}" data-w="{p_meta["data_w"]}" _width="100%">'
            f"</section></section></section></section></section></section></section>"
        )
    slides_joined = "".join(slides_html)

    return f"""{lead_bridge}  <section style="text-align: center; margin-top: 10px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      <img src="{offer_hdr['url']}" referrerpolicy="no-referrer" data-hl-fixed="1" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{offer_hdr['data_ratio']}" data-w="{offer_hdr['data_w']}" _width="100%">
    </section>
  </section>
{top_hint}  <section style="margin: 10px 0%; position: static; box-sizing: border-box;">
    <section style="display: block; width: 100%; vertical-align: top; overflow-x: auto; overflow-y: hidden; -webkit-overflow-scrolling: touch; white-space: nowrap; font-size: 0; box-sizing: border-box;">
      <section style="display: flex; flex-flow: row nowrap; align-items: flex-start; width: 450%; max-width: 450% !important; white-space: nowrap; box-sizing: border-box;">{slides_joined}</section>
    </section>
  </section>
  <section style="text-align: center; margin: 6px 0% 10px; justify-content: center; align-items: center; display: flex; flex-flow: row; gap: 10px; position: static; box-sizing: border-box;">
    <section style="display: inline-block; vertical-align: middle; line-height: 0; align-self: center; flex: 0 0 auto; box-sizing: border-box;">
      <img src="https://616699170yg-lgtm.github.io/haili-wechat-studio/outputs/assets/arrow_left.png" referrerpolicy="no-referrer" data-hl-fixed="1" width="14" height="14" style="display: inline-block; vertical-align: middle; width: 14px; height: 14px; max-width: 14px; box-sizing: border-box;" data-ratio="1" data-w="120" _width="14px">
    </section>
    <section style="display: inline-block; vertical-align: middle; flex: 0 0 auto; height: auto; align-self: center; box-sizing: border-box;">
      <section style="color: {NAVY}; font-size: 10px; letter-spacing: 0.5px; line-height: 1.4; box-sizing: border-box;">
        <p style="margin: 0px; padding: 0px; box-sizing: border-box;">{esc(texts['swipe_hint'])}</p>
      </section>
    </section>
    <section style="display: inline-block; vertical-align: middle; line-height: 0; align-self: center; flex: 0 0 auto; box-sizing: border-box;">
      <img src="https://616699170yg-lgtm.github.io/haili-wechat-studio/outputs/assets/arrow_right.png" referrerpolicy="no-referrer" data-hl-fixed="1" width="14" height="14" style="display: inline-block; vertical-align: middle; width: 14px; height: 14px; max-width: 14px; box-sizing: border-box;" data-ratio="1" data-w="120" _width="14px">
    </section>
  </section>
  <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">&nbsp;</p>
  <section style="text-align: center; margin-top: 10px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      <img src="{case_hdr['url']}" referrerpolicy="no-referrer" data-hl-fixed="1" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{case_hdr['data_ratio']}" data-w="{case_hdr['data_w']}" _width="100%">
    </section>
  </section>
  <section style="text-align: center; margin-top: 10px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      <img src="{case_long['url']}" referrerpolicy="no-referrer" data-hl-fixed="1" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{case_long['data_ratio']}" data-w="{case_long['data_w']}" _width="100%">
    </section>
  </section>
  <section style="text-align: center; font-size: 10px; color: {INK}; letter-spacing: 0.5px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;">{esc(texts['case_auth'])}</p>
  </section>
  <section style="text-align: center; margin-top: 10px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      <img src="{qr_long['url']}" referrerpolicy="no-referrer" data-hl-fixed="1" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{qr_long['data_ratio']}" data-w="{qr_long['data_w']}" _width="100%">
    </section>
  </section>
  <section style="font-size: 12px; color: {INK}; line-height: 1.8; letter-spacing: 0.5px; padding: 0px 2px; box-sizing: border-box;">
    <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">{esc(disclaimer)}</p>
  </section>"""


RENDERERS = {
    "paragraph": render_paragraph,
    "bullets": render_bullets,
    "section_header": render_section_header,
    "quote_box": render_quote_box,
    "label_card": render_label_card,
    "comparison_table": render_comparison_table,
    "source_note": render_source_note,
    "image": render_image,
    "roadmap": render_roadmap,
    "summary_card": render_summary_card,
    "closing_quote": render_closing_quote,
    "cta_line": render_cta_line,
    "stat_cards": render_stat_cards,
    "versus_box": render_versus_box,
    "qa_list": render_qa_list,
    "timeline_steps": render_timeline_steps,
    "numbered_cards": render_numbered_cards,
    "grid_cards": render_grid_cards,
    "dark_callout": render_dark_callout,
    "checklist_box": render_checklist_box,
}


def lint_editorial(body_html: str) -> list[str]:
    issues = []
    lower = body_html.lower()
    for bad in BANNED_COLORS_IN_BODY:
        if bad.lower() in lower:
            issues.append(f"命中禁用高饱和暖色: {bad}")
    for prop in BANNED_PROPS_IN_BODY:
        if prop in lower:
            issues.append(f"命中禁用噪声属性: {prop}")
    text_only = re.sub(r"<[^>]+>", "", body_html)
    for ch in set(EMOJI_RE.findall(text_only)):
        if ch not in ALLOWED_SYMBOLS:
            issues.append(f"正文包含装饰 Emoji: {ch}")
    if "~" in text_only:
        issues.append("正文包含波浪号 ~")
    if re.search(r'"[^"”]+”', text_only) or re.search(r'“[^"”]+"', text_only):
        issues.append("正文存在中英文引号混用")
    if re.search(r"<span[^>]*>\s*<p", lower):
        issues.append("存在非法 HTML 嵌套 <span><p>")
    return issues


def build_article_html(article: dict[str, Any], cfg: dict[str, Any], mode: str) -> tuple[str, list[str]]:
    ctx = get_ctx(article, cfg)
    opening = render_opening(article, ctx, mode)
    body_parts = []
    for block in article.get("blocks", []):
        btype = block.get("type")
        renderer = RENDERERS.get(btype)
        if not renderer:
            raise ValueError(f"Unsupported block type: {btype}")
        body_parts.append(renderer(block, ctx, mode))
    body_html = "\n".join(body_parts)
    issues = lint_editorial(body_html) if mode == "editorial" else []
    # Mark the boundary, not the carousel: no new wrapper or whitespace between Offer cards.
    ending = render_fixed_ending(ctx, mode).replace("<section ", '<section data-hl-ending="1" ', 1)

    font_decl = f" font-family: {FONT_SANS};" if mode == "editorial" else " text-autospace: normal;"
    inner = "\n".join([opening, body_html, ending])
    full_html = (
        f'<section data-hl-theme="{esc(ctx["theme_id"])}" style="letter-spacing: 0px; overflow-wrap: anywhere; box-sizing: border-box; font-style: normal; '
        f'font-weight: 400; text-align: justify; font-size: 16px; color: {INK};'
        f'{font_decl}">\n'
        f"{inner}\n"
        "</section>"
    )
    return full_html, issues


# The preview and studio embed exactly the same counter. Hard block boundaries
# separate words; inline emphasis and CSS wrapping must not split a token.
WORD_BLOCKS = "section article div p h1 h2 h3 h4 h5 h6 table tr th td li ul ol blockquote pre br hr".split()
# A thousands separator inside a number is not a word break ($46,350 vs. 46, 350).
WORD_TOKEN = r"(?:[0-9]{1,3}(?:,[0-9]{3}(?![0-9]))+|[A-Za-z0-9]+)(?:[./%-][A-Za-z0-9]+)*%?"
# Old drafts have no end marker. The offer banner follows this editorial bridge.
LEGACY_OFFER = "c330e0b0697982231b3a9dd30cdd7780"
LEGACY_BRIDGE = "如希望结合孩子当前背景梳理四年路径，可参考以下录取案例并联系顾问"

WORD_STATS_JS = rf"""
    const wordBlocks = new Set({json.dumps(WORD_BLOCKS)});
    const wordToken = new RegExp({json.dumps(WORD_TOKEN)}, 'g');

    function computeTextWordStats(rawText) {{
      const txt = String(rawText || '').replace(/[\u200b\ufeff]/g, '')
        .replace(/[■—]\s*（?图片来源：[^）\n]+）?/g, ' ')
        .split('\n').filter(line => !/^\s*(图源|图片来源)[:：]/.test(line)
          && line.trim() !== '{LEGACY_BRIDGE}').join('\n');
      const cjk = (txt.match(/[\u4e00-\u9fff]/g) || []).length;
      const en = (txt.match(wordToken) || []).length;
      const total = cjk + en;
      return {{ total, cjk, en, chars: txt.replace(/\s+/g, '').length, mins: Math.max(1, Math.ceil(total / 420)) }};
    }}

    function computeBodyWordStats(root) {{
      const parts = [];
      function walk(el) {{
        if (el.nodeType === 3) {{ parts.push(el.nodeValue); return; }}
        if (el.nodeType !== 1 && el.nodeType !== 11) return;
        const tag = el.localName;
        if (el.nodeType === 1) {{
          if (el.hasAttribute('data-hl-ending') ||
              (tag === 'img' && (el.getAttribute('src') || '').includes('{LEGACY_OFFER}'))) return true;
          if (el.hasAttribute('data-hl-cap') || el.hasAttribute('data-hl-source-note') || el.hasAttribute('data-hl-sticker') ||
              tag === 'style' || tag === 'script' || tag === 'template') return;
        }}
        const block = wordBlocks.has(tag);
        if (block) parts.push('\n');
        for (let node = el.firstChild; node; node = node.nextSibling) {{
          if (walk(node)) return true;
        }}
        if (block) parts.push('\n');
      }}
      walk(root);
      return computeTextWordStats(parts.join(''));
    }}
"""


# A paragraph break inside a labelled element would clone the label and its padding.
ARTICLE_TEXT_JS = r"""
    function isUiLocked(el) {
      return !window.__hlUnlockAll && !!el?.closest?.('[data-hl-ui-locked]');
    }
    function isEditorialArticle(article) {
      return !!article && (!!article.style.fontFamily || article.style.padding === '0px' || !!article.querySelector('section[style*=" 22px"]'));
    }
    function isEmptyTextNodeOrEl(el) {
      return !el || (el.textContent.replace(/[\u200B\u00A0\s]/g, '') === '' && !el.querySelector?.('img, table, hr, svg, video, iframe'));
    }
    function isPlainBodySection(sec) {
      if (!sec || sec.tagName !== 'SECTION') return false;
      if (sec.hasAttribute('data-hl-card') || sec.hasAttribute('data-hl-img-wrap') ||
          sec.hasAttribute('data-hl-sec') || sec.hasAttribute('data-hl-sec-style') ||
          sec.hasAttribute('data-hl-ending') || sec.hasAttribute('data-hl-source-note') ||
          sec.hasAttribute('data-hl-cta') || sec.hasAttribute('data-hl-ui-locked')) return false;
      const bw = [sec.style.borderLeftWidth, sec.style.borderTopWidth, sec.style.borderBottomWidth, sec.style.borderWidth].some(v => v && v !== '0px');
      if (sec.style.backgroundColor || bw) return false;
      if (sec.querySelector('[data-hl-card], [data-hl-ui-locked], [data-hl-opening-subtitle], [data-hl-sec-title], [data-hl-cap], [data-hl-list-row], [data-hl-t], img, table, hr, section')) return false;
      return !!sec.querySelector('p');
    }
    function activeArticleLine() {
      const sel = window.getSelection();
      if (!sel?.rangeCount) return null;
      const node = sel.getRangeAt(0).commonAncestorContainer;
      return (node.nodeType === 1 ? node : node.parentElement)
        ?.closest('[data-hl-opening-subtitle], [data-hl-sec-title], [data-hl-cap]');
    }
    function editableHostOf(node) {
      const el = node && (node.nodeType === 1 ? node : node.parentElement);
      return el?.closest('#detail-content, #article-root') || null;
    }
    function topBlockOf(node, host) {
      const article = host?.firstElementChild;
      if (!article) return null;
      let cur = node && (node.nodeType === 1 ? node : node.parentElement);
      while (cur && cur.parentElement !== article) cur = cur.parentElement;
      return cur && cur.parentElement === article ? cur : null;
    }
    function caretEdgeIn(range, el) {
      if (!range || !range.collapsed || !el || !el.contains(range.startContainer)) return 'none';
      const pre = document.createRange();
      pre.selectNodeContents(el);
      pre.setEnd(range.startContainer, range.startOffset);
      const post = document.createRange();
      post.selectNodeContents(el);
      post.setStart(range.endContainer, range.endOffset);
      const beforeEmpty = pre.toString().replace(/[\u200B\u00A0\s]/g, '').length === 0;
      const afterEmpty = post.toString().replace(/[\u200B\u00A0\s]/g, '').length === 0;
      if (beforeEmpty && afterEmpty) return 'both';
      if (beforeEmpty) return 'start';
      if (afterEmpty) return 'end';
      return 'middle';
    }
    function placeCaretInEl(el, atEnd, host) {
      if (!el) return null;
      const r = document.createRange();
      r.selectNodeContents(el);
      r.collapse(!atEnd);
      const sel = window.getSelection();
      if (sel) { sel.removeAllRanges(); sel.addRange(r); }
      host?.focus?.({ preventScroll: true });
      el.scrollIntoView?.({ block: 'nearest' });
      return el;
    }
    function createCleanBodyParagraphSection(article, align) {
      const isEd = isEditorialArticle(article);
      const a = (align === 'center' || align === 'right' || align === 'left') ? align : 'justify';
      const wrap = document.createElement('section');
      wrap.setAttribute('data-hl-p', '1');
      const p = document.createElement('p');
      if (isEd) {
        wrap.setAttribute('style', 'padding: 0px 22px; margin: 0px 0px 18px; box-sizing: border-box;');
        p.setAttribute('style', `white-space: normal; margin: 0px; padding: 0px; font-size: 16px; line-height: 1.85; letter-spacing: 0.025em; color: #3E3E3E; text-align: ${a}; box-sizing: border-box;`);
      } else {
        wrap.setAttribute('style', `margin: 0px 0px 20px; text-align: ${a}; letter-spacing: 0.5px; line-height: 2; padding: 0px 2px; box-sizing: border-box;`);
        p.setAttribute('style', 'white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;');
      }
      p.innerHTML = '<br>';
      wrap.appendChild(p);
      return wrap;
    }
    function repairChapterMarkers(host) {
      const article = host?.firstElementChild;
      if (!article) return;
      const isEd = isEditorialArticle(article);
      let inEnding = false;
      Array.from(article.children).forEach(blk => {
        if (blk.hasAttribute('data-hl-ending') || blk.querySelector('img[src*="arrow_left.png"], img[src*="49c24279"]')) {
          inEnding = true;
        }
        if (inEnding) return;
        // Remove legacy bare top-level <p>&nbsp;</p> right after opening quote_center box
        if (blk.tagName === 'P' && isEmptyTextNodeOrEl(blk)) {
          const prev = blk.previousElementSibling;
          if (prev && prev.hasAttribute('data-hl-card') && (!prev.style.marginBottom || prev.style.marginBottom === '0px')) {
            prev.style.marginBottom = '18px';
            blk.remove();
            return;
          }
        }
        // Upgrade legacy multi-<p> + &nbsp; plain body sections into independent <section data-hl-p="1"> paragraphs
        if (isPlainBodySection(blk) && !blk.hasAttribute('data-hl-p')) {
          const kids = Array.from(blk.children);
          if (kids.length > 0 && kids.every(k => k.tagName === 'P')) {
            const align = blk.style.textAlign || 'justify';
            const frag = document.createDocumentFragment();
            let prevWasText = false;
            kids.forEach(p => {
              const empty = isEmptyTextNodeOrEl(p);
              if (empty && prevWasText) {
                prevWasText = false; // drop build-time spacer <p>&nbsp;</p>
                return;
              }
              prevWasText = !empty;
              const sec = createCleanBodyParagraphSection(article, p.style.textAlign || align);
              const np = sec.querySelector('p');
              if (empty) {
                np.innerHTML = '<br>';
              } else {
                np.innerHTML = p.innerHTML;
                if (p.style.textIndent) np.style.textIndent = p.style.textIndent;
              }
              frag.appendChild(sec);
            });
            if (frag.childNodes.length) {
              blk.replaceWith(frag);
              return;
            }
          }
        }
        if (blk.hasAttribute('data-hl-sec')) return;
        const titleP = blk.querySelector('[data-hl-sec-title]');
        if (titleP) {
          blk.setAttribute('data-hl-sec', blk.getAttribute('data-hl-sec') || '1');
          return;
        }
        // Only upgrade legacy localStorage chapter headers that hold a 01-05 sprite/PNG badge + single title <p>
        const badgeImg = blk.querySelector('img[data-hl-fixed]');
        const src = badgeImg?.getAttribute('src') || '';
        const isNumBadge = /681dc0a090730dde|31574fffb1c363d4/.test(src);
        if (isNumBadge && blk.querySelector('p')) {
          const ps = Array.from(blk.querySelectorAll('p')).filter(p => p.textContent.trim().length >= 4);
          if (ps.length === 1) {
            blk.setAttribute('data-hl-sec', '1');
            ps[0].setAttribute('data-hl-sec-title', '1');
          }
        }
      });
    }
    function insertBodyParagraphAround(refBlock, position, host, align) {
      const article = host?.firstElementChild;
      if (!article || !refBlock || refBlock.parentElement !== article) return null;
      const wrap = createCleanBodyParagraphSection(article, align);
      const p = wrap.querySelector('p');
      if (position === 'before') article.insertBefore(wrap, refBlock);
      else article.insertBefore(wrap, refBlock.nextSibling);
      placeCaretInEl(p, false, host);
      host.dispatchEvent(new Event('input', { bubbles: true }));
      return p;
    }
    function focusOrInsertLineBefore(refBlock, host) {
      const prev = refBlock?.previousElementSibling;
      if (prev && isPlainBodySection(prev)) {
        const ps = Array.from(prev.querySelectorAll('p'));
        const lastP = ps[ps.length - 1];
        if (lastP && isEmptyTextNodeOrEl(lastP)) {
          return placeCaretInEl(lastP, false, host);
        }
      }
      window.__hlBeforeSmartEdit?.();
      return insertBodyParagraphAround(refBlock, 'before', host);
    }
    function handleChapterGapMousedown(e, host) {
      if (!host || host.getAttribute('contenteditable') !== 'true' || e.button !== 0) return false;
      const article = host.firstElementChild;
      if (!article) return false;
      // Case 1: Clicked directly on or beside a locked 01-05 chapter badge
      const secHit = e.target?.closest?.('[data-hl-sec], [data-hl-sec-style]');
      if (secHit && !window.__hlUnlockAll) {
        const titleP = secHit.querySelector('[data-hl-sec-title]');
        const inTitle = titleP && titleP.contains(e.target);
        if (!inTitle) {
          const top = topBlockOf(secHit, host);
          if (top) {
            e.preventDefault();
            focusOrInsertLineBefore(top, host);
            return true;
          }
        }
      }
      // Case 2: Clicked in the white vertical margin/gap directly above any 01-05 chapter block
      if (e.target === host || e.target === article) {
        const y = e.clientY;
        const secs = Array.from(article.children).filter(el => el.hasAttribute('data-hl-sec') || !!el.querySelector('[data-hl-sec-title]'));
        for (const sec of secs) {
          const sr = sec.getBoundingClientRect();
          const prev = sec.previousElementSibling;
          const topBound = prev ? prev.getBoundingClientRect().bottom - 4 : sr.top - 30;
          if (y >= topBound && y <= sr.top + 8) {
            e.preventDefault();
            focusOrInsertLineBefore(sec, host);
            return true;
          }
        }
      }
      return false;
    }
    function findListRowOf(p) {
      if (!p) return null;
      const marked = p.closest('[data-hl-list-row]');
      if (marked) return marked;
      const cand = p.parentElement?.tagName === 'SECTION' && p.parentElement.style.display === 'flex'
        ? p.parentElement
        : (p.parentElement?.parentElement?.tagName === 'SECTION' && p.parentElement.parentElement.style.display === 'flex'
            ? p.parentElement.parentElement : null);
      if (!cand) return null;
      const first = cand.firstElementChild;
      return (first && first.tagName === 'SPAN' && first.textContent.trim().length <= 3) ? cand : null;
    }
    function ensureFlexWrappedP(row) {
      if (!row) return null;
      const p = row.querySelector('p');
      if (p && p.parentElement === row && row.style.display === 'flex') {
        const box = document.createElement('section');
        box.setAttribute('style', 'flex: 1 1 0%; min-width: 0; box-sizing: border-box;');
        p.style.flex = '';
        row.insertBefore(box, p);
        box.appendChild(p);
      }
      row.setAttribute('data-hl-list-row', '1');
      return row.querySelector('p');
    }
    let enterHandledInTick = false;
    function markEnterHandled() {
      enterHandledInTick = true;
      queueMicrotask(() => { enterHandledInTick = false; });
    }
    function insertSoftLineBreak(host) {
      document.execCommand('insertLineBreak', false, null);
    }
    function runSmartEnter(e, host, isLineBreak) {
      const sel = window.getSelection();
      let range = sel?.rangeCount ? sel.getRangeAt(0) : null;
      if (!host) host = editableHostOf(range?.startContainer || e.target);
      const article = host?.firstElementChild;
      if (!range || !host || !article) return false;

      if (!range.collapsed) {
        const locked = window.__hlUnlockAll ? [] : Array.from(host.querySelectorAll('[data-hl-ui-locked]'));
        if (locked.some(el => range.intersectsNode(el))) return false;
        window.__hlBeforeSmartEdit?.();
        range.deleteContents();
        range = sel?.rangeCount ? sel.getRangeAt(0) : range;
      }

      const curEl = range.startContainer.nodeType === 1 ? range.startContainer : range.startContainer.parentElement;
      if (isUiLocked(curEl)) return false;

      // Table cells: Enter & Shift+Enter always insert a soft <br> inside the cell
      const cell = curEl?.closest?.('td, th');
      if (cell && host.contains(cell)) {
        e.preventDefault();
        markEnterHandled();
        insertSoftLineBreak(host);
        return true;
      }

      const line = activeArticleLine();
      if (line) {
        const top = topBlockOf(line, host);
        const edge = caretEdgeIn(range, line);
        if (line.hasAttribute('data-hl-cap')) {
          e.preventDefault();
          markEnterHandled();
          if (!isLineBreak && top) {
            if (edge === 'start') {
              window.__hlBeforeSmartEdit?.();
              insertBodyParagraphAround(top, 'before', host);
            } else if (edge === 'end' || edge === 'both') {
              window.__hlBeforeSmartEdit?.();
              insertBodyParagraphAround(top, 'after', host);
            } else {
              showToast('图源建议保持单行；移到行首或行尾按回车可新增正文段落');
            }
          } else {
            showToast('图源建议保持单行；按回车可在图片下方新增正文段落');
          }
          return true;
        }
        e.preventDefault();
        markEnterHandled();
        if (isLineBreak) {
          insertSoftLineBreak(host);
          return true;
        }
        if (line.hasAttribute('data-hl-sec-title') && top) {
          if (edge === 'start') {
            window.__hlBeforeSmartEdit?.();
            insertBodyParagraphAround(top, 'before', host);
            return true;
          }
          if (edge === 'end' || edge === 'both') {
            window.__hlBeforeSmartEdit?.();
            insertBodyParagraphAround(top, 'after', host);
            return true;
          }
          insertSoftLineBreak(host);
          return true;
        }
        if (line.hasAttribute('data-hl-opening-subtitle') && top) {
          if (edge === 'start' && window.__hlUnlockAll) {
            window.__hlBeforeSmartEdit?.();
            insertBodyParagraphAround(top, 'before', host);
            return true;
          }
          if (edge === 'end' || edge === 'both') {
            window.__hlBeforeSmartEdit?.();
            insertBodyParagraphAround(top, 'after', host);
            return true;
          }
          insertSoftLineBreak(host);
          return true;
        }
      }

      const top = topBlockOf(curEl, host);
      if (!top) return false;

      // Caret landed inside a 01-05 section header block beside the badge (outside <p>).
      const secBlock = curEl?.closest?.('[data-hl-sec], [data-hl-sec-style]') || (top.querySelector('[data-hl-sec-title]') ? top : null);
      if (secBlock && !curEl?.closest?.('p')) {
        e.preventDefault();
        markEnterHandled();
        window.__hlBeforeSmartEdit?.();
        insertBodyParagraphAround(top, 'before', host);
        return true;
      }

      const p = curEl?.closest?.('p');
      if (!p || !top.contains(p)) return false;
      const edge = caretEdgeIn(range, p);

      // Bullet / summary / checklist flex rows: vertical item split instead of flex horizontal split!
      const listRow = findListRowOf(p);
      if (listRow && top.contains(listRow)) {
        e.preventDefault();
        markEnterHandled();
        if (isLineBreak) {
          ensureFlexWrappedP(listRow);
          insertSoftLineBreak(host);
          return true;
        }
        window.__hlBeforeSmartEdit?.();
        ensureFlexWrappedP(listRow);
        const siblingRows = Array.from(listRow.parentElement.children).filter(c => findListRowOf(c.querySelector?.('p') || null) === c || c.hasAttribute?.('data-hl-list-row'));
        if (isEmptyTextNodeOrEl(p)) {
          if (siblingRows.length > 1) listRow.remove();
          insertBodyParagraphAround(top, 'after', host);
          return true;
        }
        const newRow = listRow.cloneNode(true);
        const newP = ensureFlexWrappedP(newRow);
        if (edge === 'end') {
          newP.innerHTML = '<br>';
          listRow.after(newRow);
          placeCaretInEl(newP, false, host);
        } else if (edge === 'start') {
          newP.innerHTML = '<br>';
          listRow.before(newRow);
          placeCaretInEl(p, false, host);
        } else {
          const tail = document.createRange();
          tail.selectNodeContents(p);
          tail.setStart(range.endContainer, range.endOffset);
          const frag = tail.extractContents();
          newP.innerHTML = '';
          newP.appendChild(frag);
          if (isEmptyTextNodeOrEl(newP)) newP.innerHTML = '<br>';
          if (isEmptyTextNodeOrEl(p)) p.innerHTML = '<br>';
          listRow.after(newRow);
          placeCaretInEl(newP, false, host);
        }
        host.dispatchEvent(new Event('input', { bubbles: true }));
        return true;
      }

      // Plain body paragraph (<section data-hl-p="1"><p>...</p></section>)
      if (isPlainBodySection(top)) {
        e.preventDefault();
        markEnterHandled();
        if (isLineBreak) {
          insertSoftLineBreak(host);
          return true;
        }
        window.__hlBeforeSmartEdit?.();
        const align = p.style.textAlign || top.style.textAlign || 'justify';
        if (edge === 'end' || edge === 'both') {
          insertBodyParagraphAround(top, 'after', host, align);
          return true;
        }
        if (edge === 'start') {
          const newSec = createCleanBodyParagraphSection(article, align);
          article.insertBefore(newSec, top);
          placeCaretInEl(p, false, host);
          host.dispatchEvent(new Event('input', { bubbles: true }));
          return true;
        }
        const tail = document.createRange();
        tail.selectNodeContents(p);
        tail.setStart(range.endContainer, range.endOffset);
        const frag = tail.extractContents();
        const newSec = createCleanBodyParagraphSection(article, align);
        const newP = newSec.querySelector('p');
        newP.innerHTML = '';
        newP.appendChild(frag);
        if (p.style.textIndent) newP.style.textIndent = p.style.textIndent;
        if (isEmptyTextNodeOrEl(newP)) newP.innerHTML = '<br>';
        if (isEmptyTextNodeOrEl(p)) p.innerHTML = '<br>';
        article.insertBefore(newSec, top.nextSibling);
        placeCaretInEl(newP, false, host);
        host.dispatchEvent(new Event('input', { bubbles: true }));
        return true;
      }

      // CTA line or other styled card / quote / callout:
      if (top.hasAttribute('data-hl-cta')) {
        e.preventDefault();
        markEnterHandled();
        if (isLineBreak) { insertSoftLineBreak(host); return true; }
        window.__hlBeforeSmartEdit?.();
        if (edge === 'start') insertBodyParagraphAround(top, 'before', host);
        else insertBodyParagraphAround(top, 'after', host);
        return true;
      }

      const isStyledBox = top.hasAttribute('data-hl-card') || !!top.querySelector('[data-hl-card]') ||
        !!top.style.backgroundColor || !!top.style.borderLeftWidth || !!top.style.borderWidth ||
        !!top.querySelector('section[style*="background"], section[style*="border-left"], table');
      if (isStyledBox) {
        if (isLineBreak) {
          e.preventDefault();
          markEnterHandled();
          insertSoftLineBreak(host);
          return true;
        }
        const allPs = Array.from(top.querySelectorAll('p')).filter(el => !isUiLocked(el));
        const isLastP = allPs.length > 0 && allPs[allPs.length - 1] === p;
        if (isLastP && isEmptyTextNodeOrEl(p)) {
          e.preventDefault();
          markEnterHandled();
          window.__hlBeforeSmartEdit?.();
          if (allPs.length > 1) p.remove();
          insertBodyParagraphAround(top, 'after', host);
          return true;
        }
        // Split / add clean <p> inside the styled card (second Enter on empty <p> exits card!)
        e.preventDefault();
        markEnterHandled();
        window.__hlBeforeSmartEdit?.();
        const newP = document.createElement('p');
        if (p.getAttribute('style')) newP.setAttribute('style', p.getAttribute('style'));
        newP.style.marginTop = newP.style.marginTop || '6px';
        if (edge === 'end' || edge === 'both') {
          newP.innerHTML = '<br>';
          p.after(newP);
          placeCaretInEl(newP, false, host);
        } else if (edge === 'start') {
          newP.innerHTML = '<br>';
          p.before(newP);
          placeCaretInEl(p, false, host);
        } else {
          const tail = document.createRange();
          tail.selectNodeContents(p);
          tail.setStart(range.endContainer, range.endOffset);
          newP.appendChild(tail.extractContents());
          if (isEmptyTextNodeOrEl(newP)) newP.innerHTML = '<br>';
          if (isEmptyTextNodeOrEl(p)) p.innerHTML = '<br>';
          p.after(newP);
          placeCaretInEl(newP, false, host);
        }
        host.dispatchEvent(new Event('input', { bubbles: true }));
        return true;
      }
      return false;
    }
    function mergeParagraphInto(targetP, sourceP, sourceContainerToRemove, host) {
      if (!host || !targetP || !sourceP || targetP === sourceP ||
          !host.contains(targetP) || !host.contains(sourceP) ||
          !sourceContainerToRemove || !host.contains(sourceContainerToRemove) ||
          sourceContainerToRemove.contains(targetP)) return;
      if (targetP.lastChild?.nodeName === 'BR' && targetP.textContent.replace(/[\u200B\u00A0\s]/g, '').length > 0) {
        targetP.lastChild.remove();
      }
      if (isEmptyTextNodeOrEl(targetP)) targetP.innerHTML = '';
      const marker = document.createTextNode('');
      targetP.appendChild(marker);
      if (!isEmptyTextNodeOrEl(sourceP)) {
        while (sourceP.firstChild) targetP.appendChild(sourceP.firstChild);
      }
      sourceContainerToRemove.remove();
      if (isEmptyTextNodeOrEl(targetP)) {
        targetP.innerHTML = '<br>';
        placeCaretInEl(targetP, false, host);
      } else {
        const r = document.createRange();
        r.setStartBefore(marker);
        r.collapse(true);
        marker.remove();
        const sel = window.getSelection();
        if (sel) { sel.removeAllRanges(); sel.addRange(r); }
        host?.focus?.({ preventScroll: true });
      }
      host?.dispatchEvent(new Event('input', { bubbles: true }));
    }
    function handleSmartEnterKey(e, host) {
      if (e.isComposing || !host || host.getAttribute('contenteditable') !== 'true') return false;
      const article = host.firstElementChild;
      if (!article) return false;

      // Cmd/Ctrl + Enter: instantly break out of ANY block into a new body paragraph below
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.altKey) {
        const sel = window.getSelection();
        const range = sel?.rangeCount ? sel.getRangeAt(0) : null;
        const top = topBlockOf(range?.startContainer || e.target, host);
        if (top && !isUiLocked(top)) {
          e.preventDefault();
          markEnterHandled();
          window.__hlBeforeSmartEdit?.();
          insertBodyParagraphAround(top, 'after', host);
          return true;
        }
      }

      // Smart Backspace protection: never suck body text into 12px captions, cards, or headings
      if (e.key === 'Backspace' && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const sel = window.getSelection();
        const range = sel?.rangeCount ? sel.getRangeAt(0) : null;
        if (range && range.collapsed) {
          const curEl = range.startContainer.nodeType === 1 ? range.startContainer : range.startContainer.parentElement;
          if (isUiLocked(curEl)) { e.preventDefault(); return true; }
          const cell = curEl?.closest?.('td, th');
          if (cell && host.contains(cell)) {
            if (caretEdgeIn(range, cell) === 'start' || caretEdgeIn(range, cell) === 'both') {
              e.preventDefault();
              return true;
            }
            return false;
          }
          const p = curEl?.closest?.('p');
          const top = topBlockOf(curEl, host);
          if (top && p && top.contains(p)) {
            const edge = caretEdgeIn(range, p);
            if (edge === 'start' || edge === 'both') {
              // List row item Backspace
              const listRow = findListRowOf(p);
              if (listRow && top.contains(listRow)) {
                e.preventDefault();
                const parent = listRow.parentElement;
                const rows = Array.from(parent.children).filter(c => findListRowOf(c.querySelector?.('p') || null) === c || c.hasAttribute?.('data-hl-list-row'));
                const idx = rows.indexOf(listRow);
                if (edge === 'both') {
                  window.__hlBeforeSmartEdit?.();
                  if (rows.length <= 1) {
                    const nextP = insertBodyParagraphAround(top, 'after', host);
                    top.remove();
                    if (nextP) placeCaretInEl(nextP, false, host);
                  } else {
                    const focusTarget = idx > 0 ? rows[idx - 1].querySelector('p') : rows[idx + 1]?.querySelector('p');
                    listRow.remove();
                    placeCaretInEl(focusTarget, idx > 0, host);
                    host.dispatchEvent(new Event('input', { bubbles: true }));
                  }
                  return true;
                }
                if (idx > 0) {
                  const prevP = ensureFlexWrappedP(rows[idx - 1]);
                  if (prevP) {
                    window.__hlBeforeSmartEdit?.();
                    mergeParagraphInto(prevP, p, listRow, host);
                  }
                }
                return true;
              }

              // Caption / section title / opening subtitle / CTA: block Backspace at start
              if (p.hasAttribute('data-hl-cap') || p.hasAttribute('data-hl-sec-title') ||
                  p.hasAttribute('data-hl-opening-subtitle') || top.hasAttribute('data-hl-cta')) {
                e.preventDefault();
                return true;
              }

              // Plain body paragraph at start/empty
              if (isPlainBodySection(top)) {
                const allPs = Array.from(top.querySelectorAll('p'));
                const isFirstP = allPs[0] === p;
                const brCount = p.querySelectorAll('br').length;
                if (edge === 'both' && allPs.length <= 1 && brCount <= 1 && isEmptyTextNodeOrEl(top)) {
                  const prev = top.previousElementSibling;
                  const next = top.nextElementSibling;
                  const prevPs = (prev && !isUiLocked(prev))
                    ? Array.from(prev.querySelectorAll('p')).filter(el => !isUiLocked(el))
                    : [];
                  const nextPs = (next && !isUiLocked(next))
                    ? Array.from(next.querySelectorAll('p')).filter(el => !isUiLocked(el))
                    : [];
                  if (prevPs.length || nextPs.length) {
                    e.preventDefault();
                    window.__hlBeforeSmartEdit?.();
                    top.remove();
                    if (prevPs.length) placeCaretInEl(prevPs[prevPs.length - 1], true, host);
                    else placeCaretInEl(nextPs[0], false, host);
                    host.dispatchEvent(new Event('input', { bubbles: true }));
                    return true;
                  }
                  e.preventDefault();
                  return true;
                }
                if (edge === 'start' && isFirstP) {
                  const prev = top.previousElementSibling;
                  if (prev && isPlainBodySection(prev) && !isUiLocked(prev)) {
                    e.preventDefault();
                    window.__hlBeforeSmartEdit?.();
                    const prevPs = Array.from(prev.querySelectorAll('p'));
                    const prevP = prevPs[prevPs.length - 1];
                    if (prevP && isEmptyTextNodeOrEl(prevP) && prevPs.length <= 1 && prevP.querySelectorAll('br').length <= 1) {
                      prev.remove();
                      placeCaretInEl(p, false, host);
                      host.dispatchEvent(new Event('input', { bubbles: true }));
                    } else if (prevP) {
                      mergeParagraphInto(prevP, p, allPs.length <= 1 ? top : p, host);
                    }
                    return true;
                  }
                  // Previous block is an image caption, colored card, section title, table, or locked block: block destructive merge!
                  e.preventDefault();
                  return true;
                }
              }

              // Styled card <p> at start: merge/remove only within same card, block cross-card merge on first <p>
              const cardPs = Array.from(top.querySelectorAll('p')).filter(el => !isUiLocked(el));
              const cIdx = cardPs.indexOf(p);
              if (cIdx === 0) {
                e.preventDefault();
                return true;
              }
              if (cIdx > 0 && cardPs[cIdx - 1].parentElement === p.parentElement) {
                e.preventDefault();
                window.__hlBeforeSmartEdit?.();
                if (edge === 'both' && p.querySelectorAll('br').length <= 1) {
                  const prevCardP = cardPs[cIdx - 1];
                  p.remove();
                  placeCaretInEl(prevCardP, true, host);
                  host.dispatchEvent(new Event('input', { bubbles: true }));
                } else {
                  mergeParagraphInto(cardPs[cIdx - 1], p, p, host);
                }
                return true;
              }
            }
          }
        }
      }

      // Smart Forward-Delete protection: never suck following block into caption, heading, or card
      if (e.key === 'Delete' && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const sel = window.getSelection();
        const range = sel?.rangeCount ? sel.getRangeAt(0) : null;
        if (range && range.collapsed) {
          const curEl = range.startContainer.nodeType === 1 ? range.startContainer : range.startContainer.parentElement;
          const p = curEl?.closest?.('p');
          const top = topBlockOf(curEl, host);
          if (top && p && top.contains(p)) {
            const edge = caretEdgeIn(range, p);
            if (edge === 'end' || edge === 'both') {
              const next = top.nextElementSibling;
              if (isPlainBodySection(top) && next && isPlainBodySection(next) && !isUiLocked(next)) {
                const nextP = next.querySelector('p');
                if (nextP) {
                  e.preventDefault();
                  window.__hlBeforeSmartEdit?.();
                  if (isEmptyTextNodeOrEl(nextP) && nextP.querySelectorAll('br').length <= 1) {
                    next.remove();
                    host.dispatchEvent(new Event('input', { bubbles: true }));
                  } else {
                    mergeParagraphInto(p, nextP, next, host);
                  }
                  return true;
                }
              }
              const allPs = Array.from(top.querySelectorAll('p')).filter(el => !isUiLocked(el));
              if (allPs[allPs.length - 1] === p) {
                e.preventDefault();
                return true;
              }
            }
          }
        }
      }

      if (e.key !== 'Enter' || e.ctrlKey || e.metaKey || e.altKey) return false;
      return runSmartEnter(e, host, !!e.shiftKey);
    }
    function keepArticleLine(e) {
      if (e.isComposing || !e.cancelable ||
          !['insertParagraph', 'insertLineBreak'].includes(e.inputType)) return;
      if (enterHandledInTick) {
        e.preventDefault();
        return;
      }
      const host = editableHostOf(e.target);
      runSmartEnter(e, host, e.inputType === 'insertLineBreak');
    }
    function insertArticleText(text) {
      text = text.replace(/\r\n?/g, '\n');
      if (activeArticleLine()?.hasAttribute('data-hl-cap')) text = text.replace(/\n+/g, ' ');
      const lines = text.split('\n');
      for (let i = 0; i < lines.length; i++) {
        if (i && !document.execCommand('insertLineBreak', false, null)) return false;
        if (lines[i] && !document.execCommand('insertText', false, lines[i])) return false;
      }
      return true;
    }
"""


# Both entry points preserve hand-written credits and match the same gallery URLs.
PHOTO_CREDIT_JS = """
    function updatePhotoCredit(cap, before, src, lookup, supplied) {
      function key(value) {
        if (!value || !/^https?:/i.test(value)) return value;
        try {
          const url = new URL(value);
          if (url.username || url.password) return value;
          url.hash = '';
          const file = url.origin + url.pathname;
          // Only registered static files may ignore the query. External image
          // services often use the query itself to select a different picture.
          return lookup(file) ? file : url.href;
        } catch (_) { return value; }
      }
      const current = key(src);
      const old = cap.textContent.trim();
      if (old && old !== '图源：待补充' && key(before) === current) return true;
      const credit = supplied || lookup(current);
      cap.textContent = credit || '图源：待补充';
      return !!credit;
    }
"""

DYNAMIC_TIME_JS = """
    function parseIsoDay(s) {
      const m = /^(\\d{4})-(\\d{2})-(\\d{2})$/.exec(String(s || '').trim());
      return m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : null;
    }
    function formatIsoDay(d) {
      const y = d.getFullYear();
      const m = String(d.getMonth() + 1).padStart(2, '0');
      const day = String(d.getDate()).padStart(2, '0');
      return `${y}-${m}-${day}`;
    }
    function computeDynamicTimeText(el, refDate) {
      const kind = el.getAttribute('data-hl-time');
      const ref = new Date(refDate.getFullYear(), refDate.getMonth(), refDate.getDate());
      if (kind === 'rel') {
        const evt = parseIsoDay(el.getAttribute('data-date'));
        const fallback = el.getAttribute('data-fallback') || '';
        const zeroText = el.getAttribute('data-zero') || '刚刚';
        const suffix = el.getAttribute('data-suffix') || '';
        if (!evt) return fallback;
        const diff = Math.round((ref - evt) / 86400000);
        if (diff < 0 || diff > 75) return fallback;
        let rel = '';
        if (diff <= 2) rel = zeroText;
        else if (diff <= 6) rel = '几天前';
        else if (diff <= 13) rel = '上周';
        else if (diff <= 20) rel = '上上周';
        else if (diff <= 27) rel = '三周前';
        else if (diff <= 45) rel = '一个月前';
        else rel = '一个多月前';
        return rel + suffix;
      }
      if (kind === 'phase') {
        let rules = [];
        try { rules = JSON.parse(el.getAttribute('data-rules') || '[]'); } catch (_) {}
        for (const r of rules) {
          if (r.before === 'default') return r.text;
          const cut = parseIsoDay(r.before);
          if (cut && ref < cut) return r.text;
        }
        return el.textContent;
      }
      return el.textContent;
    }
    function applyDynamicTime(root, refDate = new Date()) {
      if (!root) return 0;
      let count = 0;
      root.querySelectorAll('[data-hl-time]').forEach(el => {
        const next = computeDynamicTimeText(el, refDate);
        if (typeof next === 'string' && next.length) {
          el.textContent = next;
          count++;
        }
      });
      return count;
    }
    function unwrapDynamicTime(root) {
      if (!root) return;
      root.querySelectorAll('[data-hl-time]').forEach(el => {
        el.replaceWith(document.createTextNode(el.textContent || ''));
      });
    }
"""


def build_preview_page(title: str, mode: str, article_html: str) -> str:
    escaped_title = html.escape(title)
    labels = {
        "editorial": "海荔期刊体 (editorial · 固定样式)",
        "refined": "优化兼容版 (refined)",
        "original": "多色差异化版式 (WeChat 兼容)",
    }
    frame_pad = "24px 0px 36px" if mode == "editorial" else "24px 16px 36px"
    hdr_pad = "0 22px 14px" if mode == "editorial" else "0 2px 14px"
    mode_label = labels[mode]
    credits_path = ROOT / "outputs" / "IMAGE_CREDITS.json"
    credits = json.loads(credits_path.read_text(encoding="utf-8")) if credits_path.is_file() else []
    captions = {item["url"]: item["caption"] for item in credits if item.get("url") and item.get("caption")}
    captions_json = json.dumps(captions, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <meta name="referrer" content="no-referrer" />
  <link rel="icon" href="data:," />
  <title>{escaped_title} · 预览 [{mode_label}]</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 0 16px 56px;
      background: #ECEAE4;
      font-family: {FONT_SANS};
    }}
    .toolbar {{
      position: sticky;
      top: 0;
      z-index: 999;
      margin: 0 -16px 20px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 10px 16px;
      background: #1E2E4F;
      color: #ffffff;
      box-shadow: 0 2px 10px rgba(0, 0, 0, 0.14);
      font-size: 13px;
    }}
    .toolbar .meta {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }}
    @media (max-width: 422px) {{
      body {{ padding-inline: 0; }}
      .toolbar {{ margin-inline: 0; padding: 8px; }}
    }}
    .badge {{
      padding: 2px 9px;
      border-radius: 3px;
      background: #C9A770;
      color: #1E2E4F;
      font-weight: 700;
      font-size: 12px;
    }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    #article-root[contenteditable="true"] {{
      outline: 2px dashed #C9A770;
      outline-offset: -4px;
    }}
    #article-root img[data-hl-img="1"] {{
      cursor: pointer;
      transition: outline 0.15s ease;
    }}
    #article-root img[data-hl-img="1"]:hover {{
      outline: 3px solid #C9A770;
      outline-offset: 2px;
    }}
    button {{
      border: 1px solid rgba(255,255,255,0.28);
      background: rgba(255,255,255,0.10);
      color: #fff;
      padding: 6px 12px;
      border-radius: 5px;
      cursor: pointer;
      font-size: 12px;
      font-weight: 600;
    }}
    button.active {{
      background: #ffffff;
      color: #1E2E4F;
      border-color: #ffffff;
    }}
    button.primary {{
      background: #C9A770;
      border-color: #C9A770;
      color: #1E2E4F;
    }}
    button:hover {{ opacity: 0.9; }}
    .phone-frame {{
      width: 100%;
      max-width: 718px;
      margin: 0 auto;
      background: #ffffff;
      padding: {frame_pad};
      border-radius: 6px;
      box-shadow: 0 8px 30px rgba(30, 46, 79, 0.08);
      transition: max-width 0.2s ease;
    }}
    .phone-frame.mobile {{ max-width: 390px; }}
    .wx-header {{ padding: {hdr_pad}; border-bottom: 1px solid #F0ECE5; margin-bottom: 12px; }}
    .wx-title {{
      font-size: 21px;
      font-weight: 700;
      line-height: 1.45;
      color: #000000;
      margin: 0 0 8px;
    }}
    .wx-sub {{
      font-size: 12px;
      color: #8A8A8A;
      margin: 0;
    }}
    #img-pop {{
      position: fixed;
      z-index: 1200;
      display: none;
      flex-wrap: wrap;
      max-width: calc(100vw - 16px);
      gap: 6px;
      padding: 6px 8px;
      background: rgba(24, 34, 56, 0.95);
      border: 1px solid #C9A770;
      border-radius: 6px;
      box-shadow: 0 6px 20px rgba(0,0,0,0.25);
    }}
    #toast {{
      position: fixed;
      bottom: 24px;
      left: 50%;
      transform: translateX(-50%);
      background: rgba(30, 46, 79, 0.94);
      color: #fff;
      padding: 8px 16px;
      border-radius: 999px;
      font-size: 13px;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.2s ease;
    }}
    #toast.show {{ opacity: 1; }}
  </style>
</head>
<body>
  <div class="toolbar">
    <div class="meta">
      <span class="badge">{mode_label}</span>
      <span>海荔留学公众号排版预览</span>
      <span id="word-badge" style="padding:2px 9px;border-radius:3px;background:rgba(255,255,255,0.14);border:1px solid rgba(201,167,112,0.65);color:#FDF0D8;font-weight:700;font-size:12px;">正文字数计算中…</span>
    </div>
    <div class="actions">
      <button onclick="setWidth(true)">手机 390px</button>
      <button onclick="setWidth(false)">宽屏 718px</button>
      <button id="edit-btn" onclick="toggleEdit()">开启直接编辑</button>
      <button class="primary" onclick="copyRich()">一键复制富文本（粘进公众号）</button>
      <button onclick="copySource()">复制 HTML 源码</button>
    </div>
  </div>

  <div class="phone-frame mobile" id="frame">
    <div class="wx-header">
      <h1 class="wx-title">{escaped_title}</h1>
      <p class="wx-sub"><strong id="wx-word-inline" style="color:#1E2E4F;">正文 -- 字</strong> · 点击正文任意配图可直接换图（复制时不含本标题栏）</p>
    </div>
    <div id="article-root">
{article_html}
    </div>
  </div>

  <input type="file" id="pv-img-input" accept="image/*" style="display:none;" />
  <div id="img-pop">
    <button class="primary" onclick="pickLocalImg()">换本地图</button>
    <button onclick="pasteUrlImg()">贴链接换图</button>
    <button onclick="closeImgPop()">关闭</button>
  </div>
  <div id="toast">已复制</div>

  <script>
{WORD_STATS_JS}
{DYNAMIC_TIME_JS}
    let activeImg = null;
    const previewCaptions = {captions_json};
    const pendingImages = new WeakMap();
    function countBodyWords() {{
      const root = document.getElementById('article-root');
      if (!root) return;
      const {{ total, cjk, mins }} = computeBodyWordStats(root);
      const b1 = document.getElementById('word-badge');
      const b2 = document.getElementById('wx-word-inline');
      if (b1) b1.textContent = `正文 ${{total}} 字（约 ${{mins}} 分钟）`;
      if (b2) b2.textContent = `正文 ${{total}} 字（中文 ${{cjk}} 字）`;
    }}
    document.addEventListener('DOMContentLoaded', () => {{
      applyDynamicTime(document.getElementById('article-root'), new Date());
      countBodyWords();
    }});
    document.addEventListener('input', countBodyWords);
    const previewRoot = document.getElementById('article-root');
    function lockPreviewBlocks() {{
      const article = previewRoot.firstElementChild;
      if (!article) return;
      function lock(el) {{
        if (!el) return;
        el.setAttribute('contenteditable', 'false');
        el.setAttribute('data-hl-ui-locked', '1');
      }}
      for (let el = article.querySelector(':scope > [data-hl-ending]'); el; el = el.nextElementSibling) lock(el);
      article.querySelectorAll('img[data-hl-fixed]').forEach(img => {{
        // Only the badge is fixed, not the editable heading following it.
        if (!img.closest('[data-hl-ui-locked]')) lock(img.parentElement?.parentElement);
      }});
    }}
    function cleanPreviewClone() {{
      const clone = previewRoot.cloneNode(true);
      clone.removeAttribute('id');
      clone.removeAttribute('contenteditable');
      clone.querySelectorAll('[data-hl-ui-locked]').forEach(el => {{
        el.removeAttribute('contenteditable');
        el.removeAttribute('data-hl-ui-locked');
      }});
      applyDynamicTime(clone, new Date());
      unwrapDynamicTime(clone);
      return clone;
    }}
    function guardPreviewEdit(e) {{
      if (window.__hlUnlockAll) return false;
      const sel = window.getSelection();
      const ranges = sel?.rangeCount ? [sel.getRangeAt(0)] : [];
      if ((e.inputType === 'insertParagraph' || e.inputType === 'insertLineBreak') &&
          ranges.length === 1 && ranges[0].collapsed) return false;
      // Backspace/Delete can target a neighbouring fixed block even at a collapsed caret.
      for (const target of e.getTargetRanges?.() || []) {{
        const range = document.createRange();
        range.setStart(target.startContainer, target.startOffset);
        range.setEnd(target.endContainer, target.endOffset);
        ranges.push(range);
      }}
      const locked = previewRoot.querySelectorAll('[data-hl-ui-locked]');
      if (!ranges.some(range => Array.from(locked).some(el => range.intersectsNode(el)))) return false;
      e.preventDefault();
      showToast('选区包含固定片头、角标或片尾，请只选正文');
      return true;
    }}
{ARTICLE_TEXT_JS}
    repairChapterMarkers(previewRoot);
    previewRoot.addEventListener('mousedown', e => {{
      handleChapterGapMousedown(e, previewRoot);
    }});
    previewRoot.addEventListener('keydown', e => {{
      handleSmartEnterKey(e, previewRoot);
    }});
    previewRoot.addEventListener('beforeinput', e => {{
      if (!guardPreviewEdit(e)) keepArticleLine(e);
    }});
    previewRoot.addEventListener('paste', e => {{
      if (!previewRoot.isContentEditable || guardPreviewEdit(e)) return;
      e.preventDefault();
      const text = e.clipboardData?.getData('text/plain');
      if (!text) return showToast('请粘贴文字；更换图片请点击正文配图');
      // Keep line breaks and native undo without importing external colours or HTML.
      if (!insertArticleText(text)) {{
        showToast('粘贴失败，请先选中可编辑正文');
      }}
    }});
    previewRoot.addEventListener('click', e => {{
      const img = e.target.closest('img[data-hl-img="1"]');
      const pop = document.getElementById('img-pop');
      if (!img) {{ pop.style.display = 'none'; return; }}
      activeImg = img;
      const r = img.getBoundingClientRect();
      pop.style.display = 'flex';
      pop.style.left = '8px';
      const toolbarBottom = document.querySelector('.toolbar').getBoundingClientRect().bottom;
      pop.style.top = Math.max(8, Math.min(window.innerHeight - pop.offsetHeight - 8,
        Math.max(toolbarBottom + 8, r.top + 8))) + 'px';
      pop.style.left = Math.max(8, Math.min(window.innerWidth - 8, r.right) - pop.offsetWidth) + 'px';
    }});
    function closeImgPop() {{ document.getElementById('img-pop').style.display = 'none'; }}
    window.addEventListener('scroll', closeImgPop);
    window.addEventListener('resize', closeImgPop);
    function pickLocalImg() {{ if (activeImg) document.getElementById('pv-img-input').click(); }}
{PHOTO_CREDIT_JS}
    function changePreviewImage(target, src, local) {{
      closeImgPop();
      // Only the latest successful request for this slot may replace its photo and credit.
      const im = new Image();
      pendingImages.set(target, im);
      im.onload = im.onerror = event => {{
        if (local) URL.revokeObjectURL(src);
        if (pendingImages.get(target) !== im || !target.isConnected) return;
        pendingImages.delete(target);
        let w = im.naturalWidth, h = im.naturalHeight, output = src;
        if (event.type === 'error' || !w || !h) return showToast('图片读取失败，已保留原图');
        if (local) {{
          const c = document.createElement('canvas');
          c.width = Math.min(1080, w);
          c.height = Math.max(1, Math.round(h * c.width / w));
          const ctx = c.getContext('2d');
          if (!ctx) return showToast('图片处理失败，已保留原图');
          ctx.fillStyle = '#fff';
          ctx.fillRect(0, 0, c.width, c.height);
          ctx.drawImage(im, 0, 0, c.width, c.height);
          output = c.toDataURL('image/jpeg', 0.84);
          if (output === 'data:,') return showToast('图片过大，已保留原图');
          w = c.width;
          h = c.height;
        }}
        const wrap = target.closest('[data-hl-img-wrap]');
        if (!wrap) return;
        let cap = wrap.querySelector('[data-hl-cap]');
        if (!cap) {{
          cap = document.createElement('p');
          cap.setAttribute('data-hl-cap', '1');
          cap.style.cssText = 'margin:10px 0 0;padding:0;text-align:left;font-size:12px;color:#8A8A8A;letter-spacing:0px;line-height:1.6;font-weight:400;box-sizing:border-box;';
          wrap.appendChild(cap);
        }}
        const credit = updatePhotoCredit(cap, target.getAttribute('src'), src, key => previewCaptions[key]);
        target.src = output;
        target.setAttribute('data-w', String(w));
        target.setAttribute('data-ratio', String(h / w));
        showToast(credit ? '已替换配图和图源' : '已换图，请补充图源');
      }};
      im.src = src;
    }}
    document.getElementById('pv-img-input').addEventListener('change', e => {{
      const f = e.target.files && e.target.files[0];
      if (f && activeImg) changePreviewImage(activeImg, URL.createObjectURL(f), true);
      e.target.value = '';
    }});
    function pvInsertDroppedImage(fileOrUrl, isFile, anchorEl, pos) {{
      const rootSec = previewRoot.firstElementChild;
      if (!rootSec) return;
      const im = new Image();
      const src = isFile ? URL.createObjectURL(fileOrUrl) : fileOrUrl;
      im.onload = () => {{
        if (isFile) URL.revokeObjectURL(src);
        let out = src, w = im.naturalWidth, h = im.naturalHeight;
        if (isFile) {{
          const c = document.createElement('canvas');
          const scale = Math.min(1, 1200 / Math.max(w, 1));
          c.width = Math.max(1, Math.round(w * scale));
          c.height = Math.max(1, Math.round(h * scale));
          const ctx = c.getContext('2d');
          if (!ctx) return showToast('图片处理失败');
          ctx.drawImage(im, 0, 0, c.width, c.height);
          out = c.toDataURL('image/jpeg', 0.84);
          w = c.width; h = c.height;
        }}
        const wrap = document.createElement('section');
        wrap.setAttribute('data-hl-img-wrap', '1');
        wrap.style.cssText = 'margin:10px 0px 12px;box-sizing:border-box;';
        wrap.innerHTML = `<section style="text-align:center;margin-bottom:10px;line-height:0;box-sizing:border-box;"><img data-hl-img="1" src="${{out}}" data-w="${{w}}" data-ratio="${{(h / Math.max(w, 1)).toFixed(4)}}" style="vertical-align:middle;max-width:100%;width:100%;border-radius:4px;box-sizing:border-box;" _width="100%"></section><p data-hl-cap="1" style="margin:0px;padding:0px;text-align:left;font-size:12px;color:#8A8A8A;letter-spacing:0px;line-height:1.6;font-weight:400;box-sizing:border-box;">图源：待补充</p>`;
        let anchor = anchorEl && previewRoot.contains(anchorEl) ? anchorEl : null;
        if (anchor && anchor.closest('tr, thead, tbody, tfoot')) anchor = anchor.closest('table');
        if (anchor && anchor.parentNode && anchor !== rootSec) {{
          if (pos === 'before') anchor.before(wrap);
          else anchor.after(wrap);
        }} else {{
          rootSec.appendChild(wrap);
        }}
        countBodyWords();
        showToast('已在此位置插入配图，请补充图源');
      }};
      im.onerror = () => {{ if (isFile) URL.revokeObjectURL(src); showToast('图片读取失败'); }};
      im.src = src;
    }}
    window.addEventListener('dragover', e => {{
      const types = Array.from(e.dataTransfer?.types || []);
      if (types.includes('Files') || types.includes('text/uri-list') || types.includes('text/html')) {{
        e.preventDefault();
        e.stopPropagation();
      }}
    }});
    window.addEventListener('drop', e => {{
      const dt = e.dataTransfer;
      if (!dt) return;
      const files = Array.from(dt.files || []).filter(f => (f.type && f.type.startsWith('image/')) || /\\.(jpe?g|png|webp|gif|bmp|avif)$/i.test(f.name || ''));
      const htmlStr = dt.getData('text/html') || '';
      const hm = htmlStr.match(/<img[^>]+src=["'](https:\\/\\/[^"']+)["']/i);
      const extUrl = hm ? hm[1] : ((dt.getData('text/uri-list') || '').trim().split(/\\r?\\n/)[0] || '');
      if (!files.length && !/^https:\\/\\//i.test(extUrl)) return;
      e.preventDefault();
      e.stopPropagation();
      const hit = document.elementFromPoint(e.clientX, e.clientY);
      const wrap = hit?.closest?.('[data-hl-img-wrap]');
      const img = hit?.tagName === 'IMG' ? hit : wrap?.querySelector('img[data-hl-img="1"]');
      if (img && img.getAttribute('data-hl-img') === '1') {{
        const r = img.getBoundingClientRect();
        const ratio = r.height > 0 ? (e.clientY - r.top) / r.height : 0.5;
        if (ratio >= 0.15 && ratio <= 0.85) {{
          if (files.length) changePreviewImage(img, URL.createObjectURL(files[0]), true);
          else changePreviewImage(img, extUrl, false);
          return;
        }}
      }}
      const line = hit?.closest?.('p, li, blockquote, pre, h1, h2, h3, h4, h5, h6, [data-hl-img-wrap], table');
      const r = line ? line.getBoundingClientRect() : null;
      const pos = r && e.clientY < (r.top + r.height * 0.35) ? 'before' : 'after';
      if (files.length) files.forEach(f => pvInsertDroppedImage(f, true, line, pos));
      else pvInsertDroppedImage(extUrl, false, line, pos);
    }});
    function pasteUrlImg() {{
      if (!activeImg) return;
      const u = prompt('粘贴免版权图片或秀米图片链接（https://...）：',
        activeImg.src.startsWith('data:') ? '' : activeImg.src);
      if (!u || !u.trim()) return;
      let url;
      try {{ url = new URL(u.trim()); }} catch {{ return showToast('请粘贴完整的图片链接'); }}
      if (!['https:', 'http:'].includes(url.protocol)) return showToast('请粘贴 HTTP 或 HTTPS 图片链接');
      changePreviewImage(activeImg, url.href, false);
    }}
    function showToast(msg) {{
      const el = document.getElementById('toast');
      el.textContent = msg;
      el.classList.add('show');
      clearTimeout(showToast._t);
      showToast._t = setTimeout(() => el.classList.remove('show'), 2200);
    }}
    function setWidth(isMobile) {{
      document.getElementById('frame').classList.toggle('mobile', isMobile);
    }}
    function toggleEdit() {{
      const node = document.getElementById('article-root');
      const btn = document.getElementById('edit-btn');
      const editing = node.getAttribute('contenteditable') === 'true';
      if (!editing) lockPreviewBlocks();
      node.setAttribute('contenteditable', editing ? 'false' : 'true');
      btn.classList.toggle('active', !editing);
      btn.textContent = editing ? '开启直接编辑' : '完成编辑';
      showToast(editing ? '已退出编辑模式' : '已开启编辑：直接点击任意文字或空行即可输入');
    }}
    async function copyRich() {{
      closeImgPop();
      const node = document.getElementById('article-root');
      try {{
        const htmlBlob = new Blob([cleanPreviewClone().innerHTML], {{ type: 'text/html' }});
        const textBlob = new Blob([node.innerText], {{ type: 'text/plain' }});
        await navigator.clipboard.write([
          new ClipboardItem({{ 'text/html': htmlBlob, 'text/plain': textBlob }})
        ]);
        showToast('富文本已复制，可直接粘进公众号后台');
      }} catch (err) {{
        const clean = cleanPreviewClone();
        clean.style.cssText = 'position:fixed;left:-10000px;top:0;';
        document.body.appendChild(clean);
        const range = document.createRange();
        range.selectNodeContents(clean);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        let ok = false;
        try {{ ok = document.execCommand('copy'); }} catch (_) {{}}
        sel.removeAllRanges();
        clean.remove();
        showToast(ok ? '已用兼容模式复制富文本' : '复制失败，请检查剪贴板权限');
      }}
    }}
    async function copySource() {{
      const raw = cleanPreviewClone().innerHTML.trim();
      try {{
        await navigator.clipboard.writeText(raw);
        showToast('HTML 源码已复制');
      }} catch (err) {{
        const ta = document.createElement('textarea');
        ta.value = raw;
        document.body.appendChild(ta);
        ta.select();
        let ok = false;
        try {{ ok = document.execCommand('copy'); }} catch (_) {{}}
        ta.remove();
        showToast(ok ? 'HTML 源码已复制（兼容模式）' : '复制失败，请检查剪贴板权限');
      }}
    }}
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Haili Xiumi/WeChat layout HTML")
    parser.add_argument("input", type=Path, help="Article JSON file path")
    parser.add_argument(
        "--mode",
        choices=["original", "refined", "editorial"],
        default="original",
        help="默认 original（多色系差异化版式，100%% 微信公众号内联兼容）",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "outputs" / "latest")
    args = parser.parse_args()

    cfg = json.loads(BLOCKS_PATH.read_text(encoding="utf-8"))
    article = json.loads(args.input.read_text(encoding="utf-8"))

    inline_html, issues = build_article_html(article, cfg, args.mode)
    if issues:
        print("LINT WARNINGS:", file=sys.stderr)
        for item in issues:
            print(f"  - {item}", file=sys.stderr)
        sys.exit(2)

    preview_html = build_preview_page(article["title"], args.mode, inline_html)

    args.out.mkdir(parents=True, exist_ok=True)
    inline_path = args.out / "article_inline.html"
    preview_path = args.out / "preview.html"
    inline_path.write_text(inline_html, encoding="utf-8")
    preview_path.write_text(preview_html, encoding="utf-8")

    print(f"OK [{args.mode}] LINT=0 -> {preview_path}")
    print(f"OK [{args.mode}] -> {inline_path} ({len(inline_html.encode('utf-8'))} bytes)")


if __name__ == "__main__":
    main()
