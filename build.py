#!/usr/bin/env python3
"""
海荔留学 · 微信公众号 / 秀米排版生成器（零依赖）

默认样式：editorial（海荔期刊体 · Editorial Fixed Style）
- 主深蓝 #1E2E4F / 辅深蓝 #32436F / 香槟金 #C9A770 / 深金文字 #8B6B2F
- 正文墨灰 #2C2C2C / 注释灰 #8A8A8A / 纸感底 #F8F4EE / 细框 #E2D9CC / 淡金荧光 #FDF0D8
- 内置 3 道硬性视觉禁区自检（高饱和暖色 / 噪声属性与 Emoji / 正文波浪号与混用引号）

用法：
  python3 build.py articles/2026-12-22-study-abroad-roi.json --out outputs/2026-12-22-study-abroad-roi
  python3 build.py examples/demo_4points.json --mode original --out outputs/demo_original
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
BLOCKS_PATH = ROOT / "template_blocks.json"

# 海荔期刊体 · Editorial Fixed Style 锁定色板
ED = {
    "navy": "#1E2E4F",
    "slate": "#32436F",
    "gold": "#C9A770",
    "gold_text": "#8B6B2F",
    "ink": "#2C2C2C",
    "stone": "#8A8A8A",
    "parchment": "#F8F4EE",
    "border": "#E2D9CC",
    "highlight": "#FDF0D8",
    "white": "#FFFFFF",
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
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]"
)
ALLOWED_SYMBOLS = {"←", "→", "▸", "·", "—", "■"}


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def normalize_quotes(text: str) -> str:
    text = re.sub(r'"([^"”]+)”', r"“\1”", text)
    text = re.sub(r'“([^"”]+)"', r"“\1”", text)
    return text


def wrap_latin_numbers(escaped_html: str) -> str:
    """将文本节点中的独立英文词组/年份/数字包裹为 Georgia serif（跳过 HTML 标签与 HTML 实体）."""
    parts = re.split(r"(<[^>]+>|&(?:[a-zA-Z]+|#\d+|#x[0-9a-fA-F]+);)", escaped_html)
    out = []
    for part in parts:
        if (part.startswith("<") and part.endswith(">")) or (part.startswith("&") and part.endswith(";")):
            out.append(part)
        else:
            out.append(
                re.sub(
                    r"([A-Za-z][A-Za-z0-9\-/+.]*(?:\s+[A-Za-z0-9\-/+.]+)*|\d+(?:\.\d+)?%?)",
                    lambda m: (
                        f'<span style="font-family: {FONT_SERIF};">{m.group(0)}</span>'
                    ),
                    part,
                )
            )
    return "".join(out)


def render_inline_markup(text: str, cfg: dict[str, Any], mode: str, use_serif_nums: bool = True) -> str:
    if mode in ("refined", "editorial"):
        text = normalize_quotes(text)

    safe = esc(text)

    if mode == "editorial":
        hl_style = (
            f"background-color: {ED['highlight']}; color: {ED['ink']}; "
            "padding: 1px 4px; border-radius: 2px; font-weight: 600; "
            "box-sizing: border-box;"
        )
        strong_color = ED["navy"]
    elif mode == "refined":
        blue = cfg["tokens"]["primary_blue_rgb"]
        gold = cfg["tokens"]["accent_gold_rgb"]
        hl_style = (
            f"color: {blue}; font-weight: 700; "
            f"border-bottom: 2px dashed {gold}; padding-bottom: 1px; "
            "box-sizing: border-box;"
        )
        strong_color = blue
    else:
        blue = cfg["tokens"]["primary_blue_rgb"]
        gold = cfg["tokens"]["accent_gold_rgb"]
        hl_style = (
            f"color: {blue}; text-decoration-line: underline; "
            f"text-decoration-style: dashed; text-decoration-color: {gold}; "
            "text-decoration-thickness: 2px; box-sizing: border-box;"
        )
        strong_color = blue

    safe = re.sub(
        r"==(.+?)==",
        lambda m: (
            f'<strong style="box-sizing: border-box;"><span style="{hl_style}">{m.group(1)}</span></strong>'
            if mode == "original"
            else f'<span style="{hl_style}">{m.group(1)}</span>'
        ),
        safe,
    )
    safe = re.sub(
        r"__(.+?)__",
        lambda m: f'<strong style="color: {strong_color}; box-sizing: border-box;">{m.group(1)}</strong>',
        safe,
    )
    safe = re.sub(
        r"\*\*(.+?)\*\*",
        lambda m: f'<strong style="color: {strong_color}; font-weight: 700; box-sizing: border-box;">{m.group(1)}</strong>',
        safe,
    )
    if mode == "editorial" and use_serif_nums:
        safe = wrap_latin_numbers(safe)
    return safe


def render_opening(article: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    gif = cfg["assets"]["opening_gif"]
    hook = article.get("hook", "")
    eyebrow = article.get("eyebrow", "HILIGHTEN JOURNAL · 留学策略")

    if mode == "editorial":
        hook_html = render_inline_markup(hook, cfg, mode, use_serif_nums=False)
        return f"""  <section style="line-height: 0; text-align: center; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; box-sizing: border-box;">
      <img src="{gif['url']}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{gif['data_ratio']}" data-w="{gif['data_w']}" _width="100%">
    </section>
  </section>
  <p style="white-space: normal; margin: 0px; padding: 0px; line-height: 1.5; font-size: 16px; box-sizing: border-box;">&nbsp;</p>
  <section style="padding: 8px 22px 6px; box-sizing: border-box;">
    <section style="border-left: 3px solid {ED['navy']}; background-color: {ED['parchment']}; padding: 16px 18px; box-sizing: border-box;">
      <p style="margin: 0px 0px 8px; padding: 0px; font-size: 11px; letter-spacing: 0.16em; color: {ED['gold_text']}; font-family: {FONT_SERIF}; line-height: 1.4; box-sizing: border-box;">{esc(eyebrow)}</p>
      <p style="margin: 0px; padding: 0px; font-size: 17px; font-weight: 700; color: {ED['navy']}; line-height: 1.65; letter-spacing: 0.03em; text-align: left; box-sizing: border-box;">{hook_html}</p>
    </section>
  </section>"""

    blue = cfg["tokens"]["primary_blue_rgb"]
    hook_html = render_inline_markup(hook, cfg, mode)
    return f"""  <section style="line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; box-sizing: border-box;">
      <img src="{gif['url']}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{gif['data_ratio']}" data-w="{gif['data_w']}" _width="100%">
    </section>
  </section>
  <section style="text-align: center; color: {blue}; letter-spacing: 0.5px; line-height: 2; padding: 0px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;"><strong style="box-sizing: border-box;">{hook_html}</strong></p>
  </section>
  <p style="white-space: normal; margin: 0px; padding: 0px; line-height: 2; font-size: 16px; box-sizing: border-box;">&nbsp;</p>"""


def _wrap_ed_pad(inner: str, pad_top: str = "0px", pad_bottom: str = "0px") -> str:
    return (
        f'  <section style="padding: {pad_top} 22px {pad_bottom}; box-sizing: border-box;">\n'
        f"{inner}\n"
        f"  </section>"
    )


def render_paragraph(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    lines = block.get("lines") or [block.get("text", "")]
    raw_align = str(block.get("align", "justify")).strip().lower()
    align = raw_align if raw_align in ALLOWED_ALIGNS else "justify"

    if mode == "editorial":
        ps = "\n".join(
            f'    <p style="white-space: normal; margin: 0px 0px 18px; padding: 0px; '
            f'font-size: 16px; line-height: 1.85; letter-spacing: 0.025em; '
            f'color: {ED["ink"]}; text-align: {align}; box-sizing: border-box;">'
            f"{render_inline_markup(line, cfg, mode)}</p>"
            for line in lines
        )
        return _wrap_ed_pad(ps, pad_top="10px")

    # 29/29 原版机制：每段 margin:0; padding:0; 段与段之间用空 <p>（line-height:2 × 16px = 32px）间隔
    spacer = '    <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">&nbsp;</p>'
    rendered_lines = [
        f'    <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">{render_inline_markup(line, cfg, mode)}</p>'
        for line in lines
    ]
    ps = f"\n{spacer}\n".join(rendered_lines) + f"\n{spacer}"
    return f"""  <section style="text-align: {align}; letter-spacing: 0.5px; line-height: 2; padding: 0px 2px; box-sizing: border-box;">
{ps}
  </section>"""


def render_bullets(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    items = block.get("items", [])
    if mode == "editorial":
        rows = "\n".join(
            f"""    <section style="display: flex; flex-flow: row; align-items: flex-start; margin: 0px 0px 10px; box-sizing: border-box;">
      <span style="flex: 0 0 18px; color: {ED['gold']}; font-size: 14px; line-height: 1.85; box-sizing: border-box;">▸</span>
      <p style="flex: 1 1 0%; margin: 0px; padding: 0px; font-size: 15px; line-height: 1.8; letter-spacing: 0.025em; color: {ED['ink']}; text-align: left; box-sizing: border-box;">{render_inline_markup(item, cfg, mode)}</p>
    </section>"""
            for item in items
        )
        return _wrap_ed_pad(rows, pad_top="2px", pad_bottom="12px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    li_html = "\n".join(
        f"""      <li style="box-sizing: border-box;">
        <p style="margin: 0px 0px 6px; padding: 0px; box-sizing: border-box;"><em style="box-sizing: border-box;"><span style="color: {blue}; box-sizing: border-box;">{render_inline_markup(item, cfg, mode)}</span></em></p>
      </li>"""
        for item in items
    )
    return f"""  <section style="letter-spacing: 0.5px; line-height: 2; padding: 0px 2px; box-sizing: border-box;">
    <ul style="list-style-type: disc; box-sizing: border-box; padding-left: 20px; list-style-position: outside; margin: 4px 0px 12px;" class="list-paddingleft-2">
{li_html}
    </ul>
  </section>"""


def render_section_header(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    num_raw = str(block.get("number", "01")).zfill(2)
    title_raw = block.get("title", "")
    kicker = block.get("kicker", "")

    if mode == "editorial":
        title = render_inline_markup(title_raw, cfg, mode, use_serif_nums=False)
        num_meta = cfg["assets"]["section_numbers"].get(num_raw)
        if num_meta:
            badge_inner = (
                f'<section style="text-align: left; line-height: 0; margin: 0px 0px 8px; box-sizing: border-box;">'
                f'<section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; '
                f'width: {num_meta["width_pct"]}; height: auto; box-sizing: border-box;">'
                f'<img src="{num_meta["url"]}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" '
                f'data-ratio="{num_meta["data_ratio"]}" data-w="{num_meta["data_w"]}" _width="100%">'
                f"</section></section>"
            )
        else:
            badge_inner = (
                f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 28px; color: {ED["gold"]}; '
                f'font-family: {FONT_SERIF}; line-height: 1;">{esc(num_raw)}</p>'
            )
        kicker_html = (
            f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 11px; letter-spacing: 0.14em; '
            f'color: {ED["gold_text"]}; font-family: {FONT_SERIF}; line-height: 1.3; box-sizing: border-box;">'
            f"{esc(kicker)}</p>"
            if kicker
            else ""
        )
        inner = f"""    <section style="border-top: 1px solid {ED['border']}; padding-top: 20px; box-sizing: border-box;">
      {badge_inner}{kicker_html}
      <p style="margin: 2px 0px 0px; padding: 0px; font-size: 19px; font-weight: 700; color: {ED['navy']}; line-height: 1.5; letter-spacing: 0.02em; text-align: left; box-sizing: border-box;">{title}</p>
      <section style="width: 28px; height: 2px; background-color: {ED['gold']}; margin-top: 10px; box-sizing: border-box;"></section>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="22px", pad_bottom="14px")

    title = render_inline_markup(title_raw, cfg, mode)
    blue = cfg["tokens"]["primary_blue_rgb"]
    gold = cfg["tokens"]["accent_gold_rgb"]
    if mode == "refined":
        return f"""  <section style="text-align: left; margin-top: 24px; margin-bottom: 10px; box-sizing: border-box;">
    <section style="display: inline-block; padding: 2px 10px 4px; background-color: {blue}; border-bottom: 3px solid {gold}; border-radius: 3px; box-sizing: border-box;">
      <span style="font-size: 16px; font-weight: 700; color: #ffffff; letter-spacing: 1px; box-sizing: border-box;">{esc(num_raw)}</span>
    </section>
  </section>
  <section style="line-height: 1.6; padding: 0px 2px 8px; font-size: 20px; letter-spacing: 0.5px; color: {blue}; box-sizing: border-box;">
    <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;"><strong style="box-sizing: border-box;">{title}</strong></p>
  </section>"""

    num_meta = cfg["assets"]["section_numbers"].get(num_raw)
    if num_meta:
        badge_html = f"""  <section style="text-align: left; margin-top: 18px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: {num_meta['width_pct']}; height: auto; box-sizing: border-box;">
      <img src="{num_meta['url']}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{num_meta['data_ratio']}" data-w="{num_meta['data_w']}" _width="100%">
    </section>
  </section>"""
    else:
        badge_html = f"""  <section style="margin-top: 18px; margin-bottom: 8px; font-size: 24px; color: {blue}; box-sizing: border-box;"><strong>{esc(num_raw)}.</strong></section>"""
    return f"""{badge_html}
  <section style="line-height: 2; padding: 0px 2px; font-size: 20px; letter-spacing: 0.5px; color: {blue}; box-sizing: border-box;">
    <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;"><strong style="box-sizing: border-box;">{title}</strong></p>
  </section>"""


def render_quote_box(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    lead = block.get("lead", "")
    text = block.get("text", "")
    kicker = block.get("kicker", "")

    if mode == "editorial":
        kicker_html = (
            f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 11px; letter-spacing: 0.14em; color: {ED["gold_text"]}; font-weight: 700; box-sizing: border-box;">{esc(kicker)}</p>'
            if kicker
            else ""
        )
        lead_html = (
            f'<strong style="color: {ED["navy"]}; box-sizing: border-box;">{render_inline_markup(lead, cfg, mode)}</strong>'
            if lead
            else ""
        )
        inner = f"""    <section style="border-left: 3px solid {ED['gold']}; background-color: {ED['parchment']}; padding: 14px 16px; box-sizing: border-box;">
      {kicker_html}
      <p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.8; letter-spacing: 0.025em; color: {ED['slate']}; text-align: justify; box-sizing: border-box;">{lead_html}{render_inline_markup(text, cfg, mode)}</p>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="4px", pad_bottom="18px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    orange = cfg["tokens"]["accent_orange"]
    bg = cfg["tokens"]["card_gray_light"]
    lead_html = (
        f'<span style="color: {blue}; box-sizing: border-box;"><strong style="box-sizing: border-box;">{render_inline_markup(lead, cfg, mode)}</strong></span>'
        if lead
        else ""
    )
    return f"""  <section style="margin: 12px 0px; text-align: left; justify-content: flex-start; display: flex; flex-flow: row; position: static; box-sizing: border-box;">
    <section style="display: inline-block; width: 100%; vertical-align: top; align-self: flex-start; flex: 0 0 auto; background-color: {bg}; padding: 18px 0px; box-sizing: border-box;">
      <section style="justify-content: flex-start; display: flex; flex-flow: row; position: static; box-sizing: border-box;">
        <section style="display: inline-block; vertical-align: top; width: 22px; flex: 0 0 auto; box-sizing: border-box;">
          <section style="display: flex; justify-content: flex-end; box-sizing: border-box;">
            <section style="display: inline-block; width: 6px; height: 42px; border-right: 1px solid {orange}; margin-top: -10px; box-sizing: border-box;"></section>
            <section style="display: inline-block; width: 7px; height: 68px; border-right: 1px solid {orange}; box-sizing: border-box;"></section>
          </section>
        </section>
        <section style="display: inline-block; vertical-align: top; width: auto; flex: 1 1 0%; padding: 0px 18px 0px 12px; box-sizing: border-box;">
          <section style="text-align: justify; letter-spacing: 0.5px; line-height: 2; padding: 0px 2px; box-sizing: border-box;">
            <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">{lead_html}{render_inline_markup(text, cfg, mode)}</p>
          </section>
        </section>
      </section>
    </section>
  </section>"""


def render_label_card(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    label_raw = block.get("label", "")
    text = render_inline_markup(block.get("text", ""), cfg, mode)

    if mode == "editorial":
        inner = f"""    <section style="border: 1px solid {ED['border']}; border-top: 3px solid {ED['navy']}; background-color: {ED['white']}; border-radius: 4px; padding: 16px 18px; box-sizing: border-box;">
      <p style="margin: 0px 0px 8px; padding: 0px; font-size: 12px; letter-spacing: 0.12em; color: {ED['gold_text']}; font-weight: 700; box-sizing: border-box;">{esc(label_raw)}</p>
      <p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.85; letter-spacing: 0.025em; color: {ED['ink']}; text-align: justify; box-sizing: border-box;">{text}</p>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="6px", pad_bottom="18px")

    label = render_inline_markup(label_raw, cfg, mode)
    coral = cfg["tokens"]["accent_coral"]
    border = cfg["tokens"]["card_border"]
    bg = cfg["tokens"]["card_gray_mid"]
    if mode == "refined":
        return f"""  <section style="margin-top: 16px; margin-bottom: 14px; position: static; box-sizing: border-box;">
    <section style="padding: 0px 14px; margin-bottom: -11px; position: relative; z-index: 1; box-sizing: border-box;">
      <span style="display: inline-block; padding: 2px 10px; border-radius: 4px; font-size: 14px; background-color: #ffffff; border: 1px solid {border}; color: {coral}; font-weight: 700; box-sizing: border-box;">{label}</span>
    </section>
    <section style="border: 1px solid {border}; padding: 18px 14px 12px; background-color: {bg}; border-radius: 4px; box-sizing: border-box;">
      <section style="letter-spacing: 0.5px; line-height: 2; padding: 0px 2px; box-sizing: border-box;">
        <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">{text}</p>
      </section>
    </section>
  </section>"""
    return f"""  <section style="margin-top: 14px; margin-bottom: 14px; position: static; box-sizing: border-box;">
    <section style="padding-left: 1em; padding-right: 1em; display: inline-block; text-align: center; box-sizing: border-box;">
      <section style="display: inline-block; padding: 0.3em 0.5em; border-radius: 0.5em; font-size: 14px; text-shadow: rgb(204, 204, 204) 4px 3px; color: {coral}; box-sizing: border-box;">
        <p style="margin: 0px; padding: 0px; box-sizing: border-box;"><strong style="box-sizing: border-box;"><em style="box-sizing: border-box;">{label}</em></strong></p>
      </section>
    </section>
    <section style="border: 1px solid {border}; margin-top: -1em; padding: 20px 10px 10px; background-color: {bg}; box-sizing: border-box;">
      <section style="letter-spacing: 0.5px; line-height: 2; padding: 0px 2px; box-sizing: border-box;">
        <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">{text}</p>
      </section>
    </section>
  </section>"""


def render_comparison_table(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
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
                f'<td style="padding: 10px 8px; border-bottom: 1px solid {ED["border"]}; font-size: 13px; font-weight: 700; color: {ED["navy"]}; vertical-align: top; width: 22%; box-sizing: border-box;">{esc(dim)}</td>'
                f'<td style="padding: 10px 8px; border-bottom: 1px solid {ED["border"]}; font-size: 13px; line-height: 1.6; color: {ED["stone"]}; vertical-align: top; width: 39%; box-sizing: border-box;">{render_inline_markup(a_val, cfg, mode, use_serif_nums=False)}</td>'
                f'<td style="padding: 10px 8px; border-bottom: 1px solid {ED["border"]}; font-size: 13px; line-height: 1.6; color: {ED["ink"]}; vertical-align: top; width: 39%; box-sizing: border-box;">{render_inline_markup(b_val, cfg, mode, use_serif_nums=False)}</td>'
                f"</tr>"
            )
        rows_joined = "\n".join(tr_html)
        heading_html = (
            f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 14px; font-weight: 700; color: {ED["navy"]}; letter-spacing: 0.04em; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading
            else ""
        )
        inner = f"""    {heading_html}
    <table style="width: 100%; border-collapse: collapse; border: 1px solid {ED['border']}; border-top: 2px solid {ED['navy']}; box-sizing: border-box;">
      <tr style="background-color: {ED['navy']}; box-sizing: border-box;">
        <th style="padding: 9px 8px; font-size: 12px; font-weight: 600; color: {ED['gold']}; text-align: left; letter-spacing: 0.06em; box-sizing: border-box;">维度</th>
        <th style="padding: 9px 8px; font-size: 12px; font-weight: 600; color: #D8DFE9; text-align: left; box-sizing: border-box;">{esc(col_a)}</th>
        <th style="padding: 9px 8px; font-size: 12px; font-weight: 700; color: #FFFFFF; text-align: left; box-sizing: border-box;">{esc(col_b)}</th>
      </tr>
{rows_joined}
    </table>"""
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="20px")

    # original / refined 模式原生表格（对齐原版海荔深蓝 #32436f + #f6f6f6 + #3e3e3e + 0.5px 字距）
    blue = cfg["tokens"]["primary_blue_rgb"]
    tr_html = []
    for idx, row in enumerate(rows):
        padded = list(row) + ["", "", ""]
        dim, a_val, b_val = str(padded[0]), str(padded[1]), str(padded[2])
        bg = "#ffffff" if idx % 2 == 0 else "rgb(246, 246, 246)"
        tr_html.append(
            f'      <tr style="background-color: {bg}; box-sizing: border-box;">'
            f'<td style="padding: 8px 6px; border: 1px solid rgb(192, 200, 209); font-size: 14px; font-weight: 700; color: {blue}; vertical-align: top; width: 20%; line-height: 1.7; box-sizing: border-box;">{esc(dim)}</td>'
            f'<td style="padding: 8px 6px; border: 1px solid rgb(192, 200, 209); font-size: 14px; line-height: 1.7; color: rgb(62, 62, 62); vertical-align: top; width: 40%; box-sizing: border-box;">{render_inline_markup(a_val, cfg, mode)}</td>'
            f'<td style="padding: 8px 6px; border: 1px solid rgb(192, 200, 209); font-size: 14px; line-height: 1.7; color: rgb(62, 62, 62); vertical-align: top; width: 40%; box-sizing: border-box;">{render_inline_markup(b_val, cfg, mode)}</td>'
            f"</tr>"
        )
    rows_joined = "\n".join(tr_html)
    heading_html = (
        f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 16px; font-weight: 700; color: {blue}; letter-spacing: 0.5px; line-height: 2; box-sizing: border-box;">{esc(heading)}</p>'
        if heading
        else ""
    )
    return f"""  <section style="letter-spacing: 0.5px; line-height: 2; padding: 0px 2px; margin-bottom: 16px; box-sizing: border-box;">
    {heading_html}
    <table style="width: 100%; border-collapse: collapse; border: 1px solid rgb(192, 200, 209); box-sizing: border-box;">
      <tr style="background-color: {blue}; box-sizing: border-box;">
        <th style="padding: 8px 6px; font-size: 14px; font-weight: 700; color: #ffffff; text-align: left; border: 1px solid {blue}; box-sizing: border-box;">维度</th>
        <th style="padding: 8px 6px; font-size: 14px; font-weight: 700; color: #ffffff; text-align: left; border: 1px solid {blue}; box-sizing: border-box;">{esc(col_a)}</th>
        <th style="padding: 8px 6px; font-size: 14px; font-weight: 700; color: #ffffff; text-align: left; border: 1px solid {blue}; box-sizing: border-box;">{esc(col_b)}</th>
      </tr>
{rows_joined}
    </table>
    <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">&nbsp;</p>
  </section>"""


def render_image(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    src = block.get("src", "").strip()
    source_label = block.get("caption", "图片来源：Unsplash")

    if mode == "editorial":
        if not src:
            placeholder = esc(block.get("placeholder", "建议在秀米上传替换配图"))
            img_html = (
                f'<section style="width: 100%; padding: 44px 18px; background-color: {ED["parchment"]}; '
                f'border: 1px solid {ED["border"]}; border-radius: 4px; color: {ED["stone"]}; '
                f'font-size: 13px; line-height: 1.7; text-align: center; box-sizing: border-box;">'
                f'<span style="display: block; font-size: 11px; letter-spacing: 0.14em; color: {ED["gold_text"]}; margin-bottom: 6px; font-family: {FONT_SERIF};">IMAGE SLOT</span>'
                f"{placeholder}</section>"
            )
        else:
            img_html = (
                f'<img src="{html.escape(src, quote=True)}" '
                f'style="vertical-align: middle; max-width: 100%; width: 100%; border-radius: 4px; box-sizing: border-box;" _width="100%">'
            )
        inner = f"""    <section style="text-align: center; line-height: 0; box-sizing: border-box;">{img_html}</section>
    <p style="margin: 8px 0px 0px; padding: 0px; text-align: center; font-size: 12px; color: {ED['stone']}; letter-spacing: 0.04em; line-height: 1.5; box-sizing: border-box;">— {esc(source_label)}</p>"""
        return _wrap_ed_pad(inner, pad_top="6px", pad_bottom="20px")

    muted = cfg["tokens"]["muted_text"]
    if not src:
        placeholder = esc(block.get("placeholder", "此处在秀米中插入/替换配图"))
        inner = (
            f'<section style="width: 100%; padding: 48px 16px; background-color: #f4f6fa; '
            f'border: 1px dashed #b9c4d6; color: {cfg["tokens"]["primary_blue_rgb"]}; '
            f'font-size: 14px; text-align: center; box-sizing: border-box;">'
            f"[配图占位] {placeholder}</section>"
        )
    else:
        inner = (
            f'<img src="{html.escape(src, quote=True)}" '
            f'style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" _width="100%">'
        )
    return f"""  <section style="text-align: center; margin-top: 12px; margin-bottom: 4px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      {inner}
    </section>
  </section>
  <section style="text-align: left; font-size: 12px; color: {muted}; margin-bottom: 12px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;">■（{esc(source_label)}）</p>
  </section>"""


def render_roadmap(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    heading = render_inline_markup(block.get("heading", "三步倒推核查清单"), cfg, mode, use_serif_nums=False)
    steps = block.get("steps", [])

    if mode == "editorial":
        rows = []
        for idx, step in enumerate(steps, start=1):
            label = esc(step.get("label", ""))
            desc = render_inline_markup(step.get("desc", ""), cfg, mode)
            rows.append(f"""    <section style="display: flex; flex-flow: row; align-items: flex-start; margin: 0px 0px 14px; box-sizing: border-box;">
      <section style="flex: 0 0 22px; margin-top: 4px; width: 22px; height: 22px; background-color: {ED['navy']}; color: {ED['gold']}; font-size: 12px; font-family: {FONT_SERIF}; text-align: center; line-height: 22px; font-weight: 700; box-sizing: border-box;">{idx}</section>
      <section style="flex: 1 1 0%; padding: 0px 0px 0px 12px; box-sizing: border-box;">
        <p style="margin: 0px 0px 3px; padding: 0px; font-size: 15px; font-weight: 700; color: {ED['navy']}; line-height: 1.5; text-align: left; box-sizing: border-box;">{label}</p>
        <p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.8; letter-spacing: 0.02em; color: {ED['ink']}; text-align: justify; box-sizing: border-box;">{desc}</p>
      </section>
    </section>""")
        rows_joined = "\n".join(rows)
        inner = f"""    <section style="background-color: {ED['parchment']}; border: 1px solid {ED['border']}; border-radius: 4px; padding: 18px 16px 6px; box-sizing: border-box;">
      <p style="margin: 0px 0px 14px; padding: 0px 0px 8px; border-bottom: 1px solid {ED['border']}; font-size: 15px; font-weight: 700; color: {ED['navy']}; letter-spacing: 0.04em; text-align: left; box-sizing: border-box;">{heading}</p>
{rows_joined}
    </section>"""
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    pin_url = cfg["assets"]["roadmap_pin_icon"]["url"]
    red = cfg["tokens"]["roadmap_red"]
    pill_bg = cfg["tokens"]["roadmap_pill_bg"]
    pill_text = cfg["tokens"]["roadmap_pill_text"]
    dot_y = cfg["tokens"]["roadmap_dot_yellow"]
    rows = []
    for idx, step in enumerate(steps, start=1):
        num = idx
        label = esc(step.get("label", ""))
        desc = render_inline_markup(step.get("desc", ""), cfg, mode)
        rows.append(f"""    <section style="display: flex; flex-flow: row; align-items: stretch; margin: 0px; box-sizing: border-box;">
      <section style="flex: 0 0 28px; display: flex; flex-direction: column; align-items: center; box-sizing: border-box;">
        <section style="width: 26px; height: 26px; line-height: 26px; text-align: center; background-color: {red}; color: #ffffff; border-radius: 50%; font-size: 13px; font-weight: 700; box-sizing: border-box;">{esc(str(num))}</section>
        <section style="flex: 1 1 auto; width: 1px; background-color: rgba(248, 69, 49, 0.45); min-height: 18px; box-sizing: border-box;"></section>
      </section>
      <section style="flex: 1 1 0%; padding: 0px 0px 14px 12px; box-sizing: border-box;">
        <section style="margin-bottom: 4px; box-sizing: border-box;">
          <img src="{pin_url}" style="width: 14px; height: 14px; vertical-align: middle; margin-right: 4px; box-sizing: border-box;">
          <span style="display: inline-block; background-color: {pill_bg}; color: {pill_text}; padding: 1px 10px; border-radius: 11px; font-size: 13px; font-weight: 700; box-sizing: border-box;">{label}</span>
          <span style="display: inline-block; width: 6px; height: 6px; background-color: {dot_y}; border-radius: 50%; vertical-align: middle; margin-left: 6px; box-sizing: border-box;"></span>
        </section>
        <p style="margin: 0px; padding: 0px; letter-spacing: 0.5px; line-height: 2; font-size: 16px; box-sizing: border-box;">{desc}</p>
      </section>
    </section>""")
    body = "\n".join(rows)
    return f"""  <section style="margin: 14px 0px 8px; box-sizing: border-box;">
    <p style="margin: 0px 0px 10px; padding: 0px 2px; letter-spacing: 0.5px; line-height: 2; box-sizing: border-box;"><strong style="box-sizing: border-box;">{heading}</strong></p>
{body}
  </section>"""


def render_summary_card(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    label = block.get("label", "写在最后")
    items = block.get("items", [])
    if mode == "editorial":
        rows = "\n".join(
            f"""      <section style="display: flex; flex-flow: row; align-items: flex-start; margin: 0px 0px 10px; box-sizing: border-box;">
        <span style="flex: 0 0 18px; color: {ED['gold']}; font-size: 14px; line-height: 1.8; box-sizing: border-box;">▸</span>
        <p style="flex: 1 1 0%; margin: 0px; padding: 0px; font-size: 15px; line-height: 1.8; letter-spacing: 0.025em; color: {ED['ink']}; text-align: justify; box-sizing: border-box;">{render_inline_markup(it, cfg, mode)}</p>
      </section>"""
            for it in items
        )
        inner = f"""    <section style="border: 1px solid {ED['border']}; border-top: 3px solid {ED['gold']}; background-color: {ED['white']}; border-radius: 4px; padding: 18px 18px 8px; box-sizing: border-box;">
      <p style="margin: 0px 0px 12px; padding: 0px; font-size: 13px; letter-spacing: 0.1em; color: {ED['navy']}; font-weight: 700; box-sizing: border-box;">{esc(label)}</p>
{rows}
    </section>"""
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")
    return render_bullets({"items": items}, cfg, mode)


def render_closing_quote(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    text = block.get("text", "")
    if mode == "editorial":
        inner = f"""    <section style="border-top: 1px solid {ED['border']}; padding-top: 18px; text-align: center; box-sizing: border-box;">
      <p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.85; color: {ED['slate']}; letter-spacing: 0.04em; text-align: center; box-sizing: border-box;">{render_inline_markup(text, cfg, mode, use_serif_nums=False)}</p>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="10px", pad_bottom="10px")
    return render_cta_line({"text": text}, cfg, mode)


def render_cta_line(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    text = block.get("text", cfg["fixed_texts"]["cta_line"]).rstrip("~") if mode == "editorial" else block.get("text", cfg["fixed_texts"]["cta_line"])
    if mode == "editorial":
        inner = f"""    <section style="text-align: center; border-top: 1px solid {ED['border']}; padding-top: 16px; box-sizing: border-box;">
      <p style="margin: 0px; padding: 0px; font-size: 14px; color: {ED['stone']}; letter-spacing: 0.08em; line-height: 1.7; text-align: center; box-sizing: border-box;">{esc(text)}</p>
    </section>"""
        return _wrap_ed_pad(inner, pad_top="12px", pad_bottom="8px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    gold = cfg["tokens"]["accent_gold_rgb"]
    deco = (
        f"border-bottom: 2px solid {gold}; padding-bottom: 2px;"
        if mode == "refined"
        else f"text-decoration-line: underline; text-decoration-style: wavy; text-decoration-color: {gold}; text-decoration-thickness: 2px;"
    )
    return f"""  <section style="text-align: center; font-size: 18px; color: {blue}; margin: 20px 0px 16px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;"><span style="{deco} box-sizing: border-box;"><strong style="box-sizing: border-box;">{render_inline_markup(text, cfg, mode)}</strong></span></p>
  </section>"""


def render_stat_cards(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    theme = block.get("theme", "light")
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        cards = []
        for it in items:
            val = esc(str(it.get("value", "")))
            lbl = esc(str(it.get("label", "")))
            note = esc(str(it.get("note", "")))
            note_html = (
                f'<p style="margin: 4px 0px 0px; padding: 0px; font-size: 11px; line-height: 1.45; '
                f'color: {"#CBD5E1" if theme == "navy" else ED["stone"]}; text-align: center; box-sizing: border-box;">{note}</p>'
                if note else ""
            )
            if theme == "navy":
                cards.append(
                    f'<section style="flex: 1 1 0%; background-color: {ED["navy"]}; border-top: 2px solid {ED["gold"]}; '
                    f'border-radius: 4px; padding: 12px 8px; text-align: center; box-sizing: border-box;">'
                    f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 19px; font-weight: 700; color: {ED["gold"]}; '
                    f'font-family: {FONT_SERIF}; line-height: 1.2; text-align: center; box-sizing: border-box;">{val}</p>'
                    f'<p style="margin: 0px; padding: 0px; font-size: 12px; font-weight: 600; color: #FFFFFF; '
                    f'line-height: 1.45; text-align: center; box-sizing: border-box;">{lbl}</p>{note_html}</section>'
                )
            else:
                cards.append(
                    f'<section style="flex: 1 1 0%; background-color: {ED["parchment"]}; border: 1px solid {ED["border"]}; '
                    f'border-top: 3px solid {ED["navy"]}; border-radius: 4px; padding: 12px 8px; text-align: center; box-sizing: border-box;">'
                    f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 19px; font-weight: 700; color: {ED["navy"]}; '
                    f'font-family: {FONT_SERIF}; line-height: 1.2; text-align: center; box-sizing: border-box;">{val}</p>'
                    f'<p style="margin: 0px; padding: 0px; font-size: 12px; font-weight: 700; color: {ED["ink"]}; '
                    f'line-height: 1.45; text-align: center; box-sizing: border-box;">{lbl}</p>{note_html}</section>'
                )
        hdr = (
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; font-weight: 700; color: {ED["navy"]}; '
            f'letter-spacing: 0.05em; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading else ""
        )
        inner = f'{hdr}<section style="display: flex; flex-flow: row; gap: 8px; align-items: stretch; box-sizing: border-box;">{"".join(cards)}</section>'
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    gold = cfg["tokens"]["accent_gold_rgb"]
    cards = []
    for it in items:
        val = esc(str(it.get("value", "")))
        lbl = esc(str(it.get("label", "")))
        note = esc(str(it.get("note", "")))
        if theme == "navy":
            note_html = (
                f'<p style="margin: 4px 0px 0px; padding: 0px; font-size: 11px; line-height: 1.45; color: rgb(208, 216, 234); text-align: center; box-sizing: border-box;">{note}</p>'
                if note else ""
            )
            cards.append(
                f'<section style="flex: 1 1 0%; background-color: {blue}; border-top: 3px solid {gold}; '
                f'border-radius: 4px; padding: 12px 6px; text-align: center; box-sizing: border-box;">'
                f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 19px; font-weight: 700; color: {gold}; line-height: 1.25; text-align: center; box-sizing: border-box;">{val}</p>'
                f'<p style="margin: 0px; padding: 0px; font-size: 12px; font-weight: 700; color: #ffffff; line-height: 1.45; text-align: center; box-sizing: border-box;">{lbl}</p>{note_html}</section>'
            )
        else:
            note_html = (
                f'<p style="margin: 4px 0px 0px; padding: 0px; font-size: 11px; line-height: 1.45; color: rgb(138, 138, 138); text-align: center; box-sizing: border-box;">{note}</p>'
                if note else ""
            )
            cards.append(
                f'<section style="flex: 1 1 0%; background-color: rgb(244, 246, 251); border: 1px solid rgb(214, 221, 234); '
                f'border-top: 3px solid {blue}; border-radius: 4px; padding: 12px 6px; text-align: center; box-sizing: border-box;">'
                f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 19px; font-weight: 700; color: {blue}; line-height: 1.25; text-align: center; box-sizing: border-box;">{val}</p>'
                f'<p style="margin: 0px; padding: 0px; font-size: 12px; font-weight: 700; color: rgb(62, 62, 62); line-height: 1.45; text-align: center; box-sizing: border-box;">{lbl}</p>{note_html}</section>'
            )
    hdr = (
        f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 15px; font-weight: 700; color: {blue}; letter-spacing: 0.5px; line-height: 1.8; box-sizing: border-box;">{esc(heading)}</p>'
        if heading else ""
    )
    return f"""  <section style="margin: 12px 2px 18px; box-sizing: border-box;">
    {hdr}<section style="display: flex; flex-flow: row; gap: 8px; align-items: stretch; box-sizing: border-box;">{"".join(cards)}</section>
  </section>"""


def render_versus_box(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    left_title = esc(block.get("left_title", "常见误区"))
    right_title = esc(block.get("right_title", "更稳走法"))
    left_items = block.get("left_items", [])
    right_items = block.get("right_items", [])

    if mode == "editorial":
        l_rows = "".join(
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; line-height: 1.7; color: {ED["stone"]}; text-align: left; box-sizing: border-box;">· {render_inline_markup(x, cfg, mode, use_serif_nums=False)}</p>'
            for x in left_items
        )
        r_rows = "".join(
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; line-height: 1.7; color: {ED["ink"]}; text-align: left; box-sizing: border-box;">▸ {render_inline_markup(x, cfg, mode, use_serif_nums=False)}</p>'
            for x in right_items
        )
        hdr = (
            f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 14px; font-weight: 700; color: {ED["navy"]}; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading else ""
        )
        inner = (
            f'{hdr}<section style="display: flex; flex-flow: row; gap: 10px; align-items: stretch; box-sizing: border-box;">'
            f'<section style="flex: 1 1 0%; background-color: #F3F2EE; border-top: 3px solid {ED["stone"]}; border-radius: 0px 0px 4px 4px; padding: 12px 10px 6px; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; font-weight: 700; color: {ED["stone"]}; text-align: left; box-sizing: border-box;">{left_title}</p>{l_rows}</section>'
            f'<section style="flex: 1 1 0%; background-color: {ED["parchment"]}; border: 1px solid {ED["border"]}; border-top: 3px solid {ED["navy"]}; border-radius: 0px 0px 4px 4px; padding: 12px 10px 6px; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13px; font-weight: 700; color: {ED["navy"]}; text-align: left; box-sizing: border-box;">{right_title}</p>{r_rows}</section></section>'
        )
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    l_rows = "".join(
        f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13.5px; line-height: 1.75; color: rgb(92, 96, 104); text-align: left; box-sizing: border-box;">· {render_inline_markup(x, cfg, mode)}</p>'
        for x in left_items
    )
    r_rows = "".join(
        f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 13.5px; line-height: 1.75; color: rgb(46, 50, 56); text-align: left; box-sizing: border-box;">▸ {render_inline_markup(x, cfg, mode)}</p>'
        for x in right_items
    )
    hdr = (
        f'<p style="margin: 0px 0px 8px; padding: 0px; font-size: 16px; font-weight: 700; color: {blue}; letter-spacing: 0.5px; line-height: 1.8; box-sizing: border-box;">{esc(heading)}</p>'
        if heading else ""
    )
    return f"""  <section style="margin: 14px 2px 18px; box-sizing: border-box;">
    {hdr}<section style="display: flex; flex-flow: row; gap: 8px; align-items: stretch; box-sizing: border-box;">
      <section style="flex: 1 1 0%; background-color: rgb(245, 245, 247); border-top: 3px solid rgb(154, 162, 177); border-radius: 0px 0px 6px 6px; padding: 12px 10px 6px; box-sizing: border-box;">
        <p style="margin: 0px 0px 8px; padding: 0px; font-size: 14px; font-weight: 700; color: rgb(100, 106, 118); box-sizing: border-box;">{left_title}</p>
        {l_rows}
      </section>
      <section style="flex: 1 1 0%; background-color: rgb(253, 247, 232); border-top: 3px solid {blue}; border-radius: 0px 0px 6px 6px; padding: 12px 10px 6px; box-sizing: border-box;">
        <p style="margin: 0px 0px 8px; padding: 0px; font-size: 14px; font-weight: 700; color: {blue}; box-sizing: border-box;">{right_title}</p>
        {r_rows}
      </section>
    </section>
  </section>"""


def render_qa_list(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        cards = []
        for idx, it in enumerate(items, 1):
            q = esc(it.get("q", ""))
            a = render_inline_markup(it.get("a", ""), cfg, mode)
            cards.append(
                f'<section style="margin: 0px 0px 12px; border: 1px solid {ED["border"]}; border-radius: 4px; overflow: hidden; box-sizing: border-box;">'
                f'<section style="background-color: {ED["navy"]}; padding: 9px 14px; box-sizing: border-box;">'
                f'<p style="margin: 0px; padding: 0px; font-size: 14px; font-weight: 700; color: #FFFFFF; line-height: 1.55; text-align: left; box-sizing: border-box;">'
                f'<span style="color: {ED["gold"]}; font-family: {FONT_SERIF}; margin-right: 6px;">Q{idx}.</span>{q}</p></section>'
                f'<section style="background-color: {ED["parchment"]}; padding: 12px 14px; box-sizing: border-box;">'
                f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.85; color: {ED["ink"]}; text-align: justify; box-sizing: border-box;">{a}</p></section></section>'
            )
        hdr = (
            f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 14px; font-weight: 700; color: {ED["navy"]}; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading else ""
        )
        return _wrap_ed_pad(hdr + "".join(cards), pad_top="8px", pad_bottom="14px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    gold = cfg["tokens"]["accent_gold_rgb"]
    cards = []
    for idx, it in enumerate(items, 1):
        q = esc(it.get("q", ""))
        a = render_inline_markup(it.get("a", ""), cfg, mode)
        cards.append(
            f'<section style="margin: 0px 0px 14px; border: 1px solid rgb(214, 221, 234); border-radius: 6px; overflow: hidden; box-sizing: border-box;">'
            f'<section style="background-color: {blue}; padding: 9px 14px; box-sizing: border-box;">'
            f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; font-weight: 700; color: #ffffff; line-height: 1.6; box-sizing: border-box;">'
            f'<span style="color: {gold}; margin-right: 6px;">Q{idx} ·</span>{q}</p></section>'
            f'<section style="background-color: rgb(247, 248, 251); padding: 12px 14px; box-sizing: border-box;">'
            f'<p style="margin: 0px; padding: 0px; font-size: 15px; line-height: 1.9; letter-spacing: 0.4px; color: rgb(62, 62, 62); text-align: justify; box-sizing: border-box;">{a}</p></section></section>'
        )
    hdr = (
        f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 16px; font-weight: 700; color: {blue}; letter-spacing: 0.5px; box-sizing: border-box;">{esc(heading)}</p>'
        if heading else ""
    )
    return f"""  <section style="margin: 14px 2px 12px; box-sizing: border-box;">
    {hdr}{"".join(cards)}
  </section>"""


def render_timeline_steps(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        rows = []
        for idx, it in enumerate(items):
            t_str = esc(it.get("time", ""))
            title = esc(it.get("title", ""))
            desc = render_inline_markup(it.get("desc", ""), cfg, mode)
            mb = "0px" if idx == len(items) - 1 else "14px"
            rows.append(
                f'<section style="margin: 0px 0px {mb}; padding-left: 14px; border-left: 2px solid {ED["gold"]}; box-sizing: border-box;">'
                f'<p style="margin: 0px 0px 3px; padding: 0px; font-size: 11px; font-weight: 700; letter-spacing: 0.1em; color: {ED["gold_text"]}; text-align: left; box-sizing: border-box;">{t_str}</p>'
                f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 15px; font-weight: 700; color: {ED["navy"]}; text-align: left; box-sizing: border-box;">{title}</p>'
                f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.8; color: {ED["ink"]}; text-align: justify; box-sizing: border-box;">{desc}</p></section>'
            )
        hdr = (
            f'<p style="margin: 0px 0px 12px; padding: 0px; font-size: 15px; font-weight: 700; color: {ED["navy"]}; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading else ""
        )
        inner = f'<section style="background-color: {ED["parchment"]}; border: 1px solid {ED["border"]}; border-radius: 4px; padding: 16px 16px; box-sizing: border-box;">{hdr}{"".join(rows)}</section>'
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    rows = []
    for idx, it in enumerate(items):
        t_str = esc(it.get("time", ""))
        title = esc(it.get("title", ""))
        desc = render_inline_markup(it.get("desc", ""), cfg, mode)
        mb = "0px" if idx == len(items) - 1 else "14px"
        rows.append(
            f'<section style="margin: 0px 0px {mb}; padding: 10px 12px 10px 14px; background-color: rgb(246, 248, 252); border-left: 3px solid {blue}; border-radius: 0px 6px 6px 0px; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 4px; padding: 0px; line-height: 1.5; box-sizing: border-box;">'
            f'<span style="display: inline-block; background-color: {blue}; color: #ffffff; font-size: 11px; font-weight: 700; padding: 1px 8px; border-radius: 3px; margin-right: 8px; vertical-align: middle;">{t_str}</span>'
            f'<strong style="font-size: 15px; color: {blue}; vertical-align: middle;">{title}</strong></p>'
            f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.85; letter-spacing: 0.4px; color: rgb(62, 62, 62); text-align: justify; box-sizing: border-box;">{desc}</p></section>'
        )
    hdr = (
        f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 16px; font-weight: 700; color: {blue}; letter-spacing: 0.5px; box-sizing: border-box;">{esc(heading)}</p>'
        if heading else ""
    )
    return f"""  <section style="margin: 14px 2px 18px; box-sizing: border-box;">
    {hdr}{"".join(rows)}
  </section>"""


def render_numbered_cards(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    heading = block.get("heading", "")
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        cards = []
        for idx, it in enumerate(items, 1):
            num = esc(str(it.get("num") or f"{idx:02d}"))
            title = esc(it.get("title", ""))
            desc = render_inline_markup(it.get("desc", ""), cfg, mode)
            cards.append(
                f'<section style="display: flex; flex-flow: row; align-items: flex-start; gap: 12px; margin: 0px 0px 10px; padding: 12px 14px; background-color: {ED["parchment"]}; border: 1px solid {ED["border"]}; border-left: 3px solid {ED["navy"]}; border-radius: 3px; box-sizing: border-box;">'
                f'<span style="flex: 0 0 26px; font-family: {FONT_SERIF}; font-size: 18px; font-weight: 700; color: {ED["gold_text"]}; line-height: 1.35;">{num}</span>'
                f'<section style="flex: 1 1 0%; box-sizing: border-box;">'
                f'<p style="margin: 0px 0px 3px; padding: 0px; font-size: 15px; font-weight: 700; color: {ED["navy"]}; text-align: left; box-sizing: border-box;">{title}</p>'
                f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.8; color: {ED["ink"]}; text-align: justify; box-sizing: border-box;">{desc}</p></section></section>'
            )
        hdr = (
            f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 14px; font-weight: 700; color: {ED["navy"]}; text-align: left; box-sizing: border-box;">{esc(heading)}</p>'
            if heading else ""
        )
        return _wrap_ed_pad(hdr + "".join(cards), pad_top="6px", pad_bottom="14px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    cards = []
    for idx, it in enumerate(items, 1):
        num = esc(str(it.get("num") or f"{idx:02d}"))
        title = esc(it.get("title", ""))
        desc = render_inline_markup(it.get("desc", ""), cfg, mode)
        cards.append(
            f'<section style="display: flex; flex-flow: row; align-items: flex-start; gap: 10px; margin: 0px 0px 10px; padding: 12px 14px; background-color: rgb(244, 246, 251); border-left: 3px solid {blue}; border-radius: 4px; box-sizing: border-box;">'
            f'<span style="flex: 0 0 28px; font-size: 18px; font-weight: 700; color: {blue}; line-height: 1.4;">{num}</span>'
            f'<section style="flex: 1 1 0%; box-sizing: border-box;">'
            f'<p style="margin: 0px 0px 4px; padding: 0px; font-size: 15px; font-weight: 700; color: {blue}; line-height: 1.5; box-sizing: border-box;">{title}</p>'
            f'<p style="margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.85; letter-spacing: 0.4px; color: rgb(62, 62, 62); text-align: justify; box-sizing: border-box;">{desc}</p></section></section>'
        )
    hdr = (
        f'<p style="margin: 0px 0px 10px; padding: 0px; font-size: 16px; font-weight: 700; color: {blue}; letter-spacing: 0.5px; box-sizing: border-box;">{esc(heading)}</p>'
        if heading else ""
    )
    return f"""  <section style="margin: 12px 2px 16px; box-sizing: border-box;">
    {hdr}{"".join(cards)}
  </section>"""


def render_dark_callout(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    kicker = esc(block.get("kicker", ""))
    text_raw = block.get("text", "")

    if mode == "editorial":
        # Avoid navy **strong** inside dark navy card
        plain_clean = re.sub(r"\*\*(.+?)\*\*", r'<strong style="color: #FFFFFF; font-weight: 700;">\1</strong>', esc(normalize_quotes(text_raw)))
        plain_clean = re.sub(r"==(.+?)==", rf'<strong style="color: {ED["gold"]}; font-weight: 700;">\1</strong>', plain_clean)
        k_html = (
            f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 11px; letter-spacing: 0.16em; color: {ED["gold"]}; font-weight: 700; text-align: left; box-sizing: border-box;">{kicker}</p>'
            if kicker else ""
        )
        inner = (
            f'<section style="background-color: {ED["navy"]}; padding: 18px 20px; border-radius: 4px; box-sizing: border-box;">'
            f'<section style="border-top: 1px solid {ED["gold"]}; border-bottom: 1px solid {ED["gold"]}; padding: 14px 2px; box-sizing: border-box;">'
            f'{k_html}<p style="margin: 0px; padding: 0px; font-size: 15.5px; line-height: 1.9; letter-spacing: 0.03em; color: #F8F4EE; text-align: justify; box-sizing: border-box;">{plain_clean}</p>'
            f'</section></section>'
        )
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    gold = cfg["tokens"]["accent_gold_rgb"]
    plain_clean = re.sub(r"\*\*(.+?)\*\*", r'<strong style="color: #ffffff; font-weight: 700;">\1</strong>', esc(text_raw))
    plain_clean = re.sub(r"==(.+?)==", rf'<strong style="color: {gold}; font-weight: 700;">\1</strong>', plain_clean)
    k_html = (
        f'<p style="margin: 0px 0px 6px; padding: 0px; font-size: 12px; letter-spacing: 1.5px; color: {gold}; font-weight: 700; box-sizing: border-box;">{kicker}</p>'
        if kicker else ""
    )
    return f"""  <section style="margin: 16px 2px 18px; background-color: {blue}; padding: 16px 18px; border-radius: 6px; box-sizing: border-box;">
    <section style="border-left: 3px solid {gold}; padding-left: 12px; box-sizing: border-box;">
      {k_html}<p style="margin: 0px; padding: 0px; font-size: 15.5px; line-height: 1.9; letter-spacing: 0.5px; color: #ffffff; text-align: justify; box-sizing: border-box;">{plain_clean}</p>
    </section>
  </section>"""


def render_checklist_box(block: dict[str, Any], cfg: dict[str, Any], mode: str) -> str:
    heading = esc(block.get("heading", "行动核查清单"))
    items = block.get("items", [])
    if not items:
        return ""

    if mode == "editorial":
        rows = "".join(
            f'<section style="display: flex; flex-flow: row; align-items: flex-start; gap: 8px; margin: 0px 0px 9px; box-sizing: border-box;">'
            f'<span style="flex: 0 0 14px; color: {ED["gold_text"]}; font-size: 12px; line-height: 1.85;">■</span>'
            f'<p style="flex: 1 1 0%; margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.8; color: {ED["ink"]}; text-align: justify; box-sizing: border-box;">{render_inline_markup(x, cfg, mode)}</p></section>'
            for x in items
        )
        inner = (
            f'<section style="border: 1px solid {ED["border"]}; background-color: {ED["white"]}; border-radius: 4px; overflow: hidden; box-sizing: border-box;">'
            f'<section style="background-color: {ED["parchment"]}; border-bottom: 1px solid {ED["border"]}; padding: 9px 14px; box-sizing: border-box;">'
            f'<p style="margin: 0px; padding: 0px; font-size: 13px; font-weight: 700; color: {ED["navy"]}; letter-spacing: 0.06em; text-align: left; box-sizing: border-box;">{heading}</p></section>'
            f'<section style="padding: 12px 14px 6px; box-sizing: border-box;">{rows}</section></section>'
        )
        return _wrap_ed_pad(inner, pad_top="8px", pad_bottom="18px")

    blue = cfg["tokens"]["primary_blue_rgb"]
    rows = "".join(
        f'<section style="display: flex; flex-flow: row; align-items: flex-start; gap: 8px; margin: 0px 0px 9px; box-sizing: border-box;">'
        f'<span style="flex: 0 0 14px; color: {blue}; font-size: 12px; line-height: 1.9;">■</span>'
        f'<p style="flex: 1 1 0%; margin: 0px; padding: 0px; font-size: 14.5px; line-height: 1.85; letter-spacing: 0.4px; color: rgb(62, 62, 62); text-align: justify; box-sizing: border-box;">{render_inline_markup(x, cfg, mode)}</p></section>'
        for x in items
    )
    return f"""  <section style="margin: 14px 2px 18px; border: 1px solid rgb(192, 200, 209); border-radius: 6px; overflow: hidden; box-sizing: border-box;">
    <section style="background-color: rgb(242, 245, 250); border-bottom: 1px solid rgb(214, 221, 234); padding: 9px 14px; box-sizing: border-box;">
      <p style="margin: 0px; padding: 0px; font-size: 14.5px; font-weight: 700; color: {blue}; letter-spacing: 0.5px; box-sizing: border-box;">{heading}</p>
    </section>
    <section style="padding: 12px 14px 6px; background-color: #ffffff; box-sizing: border-box;">
      {rows}
    </section>
  </section>"""


def render_fixed_ending(cfg: dict[str, Any], mode: str) -> str:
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
        muted = ED["stone"]
        hint_color = ED["gold_text"]
        top_hint = (
            f"""  <section style="text-align: center; font-size: 12px; color: {hint_color}; letter-spacing: 0.1em; margin: 0px 0px 8px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;">← 左右滑动查看全部录取捷报 →</p>
  </section>\n"""
        )
        disclaimer = texts["disclaimer_refined"]
        lead_bridge = (
            f"""  <section style="text-align: center; padding: 14px 22px 6px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; font-size: 13px; color: {muted}; letter-spacing: 0.08em; box-sizing: border-box;">如希望结合孩子当前背景梳理四年路径，可参考以下录取案例并联系顾问</p>
  </section>\n"""
        )
    elif mode == "refined":
        slide_border = cfg["tokens"]["primary_blue_rgb"]
        muted = cfg["tokens"]["muted_text"]
        top_hint = (
            f"""  <section style="text-align: center; font-size: 12px; color: {muted}; letter-spacing: 0.5px; margin: 0px 0px 6px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;">← 左右滑动查看全部录取院校 →</p>
  </section>\n"""
        )
        disclaimer = texts["disclaimer_refined"]
        lead_bridge = ""
    else:
        slide_border = cfg["tokens"]["primary_blue_rgb"]
        muted = cfg["tokens"]["muted_text"]
        top_hint = ""
        disclaimer = texts["disclaimer_original"]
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
            f'<img src="{url}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{p_meta["data_ratio"]}" data-w="{p_meta["data_w"]}" _width="100%">'
            f'</section></section></section></section></section></section></section>'
        )
    # 严禁在 inline-block / flex 卡片间插入换行或空格，防止第 10 张折到第二行
    slides_joined = "".join(slides_html)

    return f"""{lead_bridge}  <section style="text-align: center; margin-top: 10px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      <img src="{offer_hdr['url']}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{offer_hdr['data_ratio']}" data-w="{offer_hdr['data_w']}" _width="100%">
    </section>
  </section>
{top_hint}  <section style="margin: 10px 0%; position: static; box-sizing: border-box;">
    <section style="display: block; width: 100%; vertical-align: top; overflow-x: auto; overflow-y: hidden; -webkit-overflow-scrolling: touch; white-space: nowrap; font-size: 0; box-sizing: border-box;">
      <section style="display: flex; flex-flow: row nowrap; align-items: flex-start; width: 450%; max-width: 450% !important; white-space: nowrap; box-sizing: border-box;">{slides_joined}</section>
    </section>
  </section>
  <section style="text-align: center; margin: 5px 0% 10px; justify-content: center; display: flex; flex-flow: row; position: static; box-sizing: border-box;">
    <section style="display: inline-block; vertical-align: middle; width: 10%; line-height: 0; align-self: center; flex: 0 0 auto; box-sizing: border-box;">
      <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 30%; height: auto; box-sizing: border-box;">
        <svg preserveAspectRatio="none" width="100%" height="100%" viewBox="0 0 150 150" style="max-width: 100%; width: 100%; box-sizing: border-box;">
          <image xlink:href="{arrow_url}" width="100%" height="100%" style="box-sizing: border-box;"></image>
        </svg>
      </section>
    </section>
    <section style="display: inline-block; vertical-align: middle; width: auto; min-width: 10%; max-width: 100%; flex: 0 0 auto; height: auto; align-self: center; box-sizing: border-box;">
      <section style="color: {muted}; font-size: 10px; letter-spacing: 0.5px; box-sizing: border-box;">
        <p style="margin: 0px; padding: 0px; box-sizing: border-box;">{esc(texts['swipe_hint'])}</p>
      </section>
    </section>
    <section style="display: inline-block; vertical-align: middle; width: 10%; line-height: 0; align-self: center; flex: 0 0 auto; box-sizing: border-box;">
      <section style="margin: 0px 0%; transform: rotateY(180deg); -webkit-transform: rotateY(180deg); line-height: 0; position: static; box-sizing: border-box;">
        <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 30%; height: auto; box-sizing: border-box;">
          <svg preserveAspectRatio="none" width="100%" height="100%" viewBox="0 0 150 150" style="max-width: 100%; width: 100%; box-sizing: border-box;">
            <image xlink:href="{arrow_url}" width="100%" height="100%" style="box-sizing: border-box;"></image>
          </svg>
        </section>
      </section>
    </section>
  </section>
  <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">&nbsp;</p>
  <section style="text-align: center; margin-top: 10px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      <img src="{case_hdr['url']}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{case_hdr['data_ratio']}" data-w="{case_hdr['data_w']}" _width="100%">
    </section>
  </section>
  <section style="text-align: center; margin-top: 10px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      <img src="{case_long['url']}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{case_long['data_ratio']}" data-w="{case_long['data_w']}" _width="100%">
    </section>
  </section>
  <section style="text-align: center; font-size: 10px; color: {muted}; letter-spacing: 0.5px; box-sizing: border-box;">
    <p style="margin: 0px; padding: 0px; box-sizing: border-box;">{esc(texts['case_auth'])}</p>
  </section>
  <section style="text-align: center; margin-top: 10px; margin-bottom: 10px; line-height: 0; position: static; box-sizing: border-box;">
    <section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;">
      <img src="{qr_long['url']}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="{qr_long['data_ratio']}" data-w="{qr_long['data_w']}" _width="100%">
    </section>
  </section>
  <section style="font-size: 12px; color: {muted}; line-height: 1.8; letter-spacing: 0.5px; padding: 0px 2px; box-sizing: border-box;">
    <p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">{esc(disclaimer)}</p>
  </section>"""


RENDERERS = {
    "paragraph": render_paragraph,
    "bullets": render_bullets,
    "section_header": render_section_header,
    "quote_box": render_quote_box,
    "label_card": render_label_card,
    "comparison_table": render_comparison_table,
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
    "dark_callout": render_dark_callout,
    "checklist_box": render_checklist_box,
}


def lint_editorial(body_html: str) -> list[str]:
    """硬性视觉禁区自检（仅检查正文区，不检查固定片头片尾）."""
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
    opening = render_opening(article, cfg, mode)
    body_parts = []
    for block in article.get("blocks", []):
        btype = block.get("type")
        renderer = RENDERERS.get(btype)
        if not renderer:
            raise ValueError(f"Unsupported block type: {btype}")
        body_parts.append(renderer(block, cfg, mode))
    body_html = "\n".join(body_parts)
    issues = lint_editorial(body_html) if mode == "editorial" else []
    ending = render_fixed_ending(cfg, mode)

    base_color = ED["ink"] if mode == "editorial" else "rgb(62, 62, 62)"
    font_decl = f" font-family: {FONT_SANS};" if mode == "editorial" else " text-autospace: normal;"
    inner = "\n".join([opening, body_html, ending])
    full_html = (
        f'<section style="letter-spacing: 0px; box-sizing: border-box; font-style: normal; '
        f'font-weight: 400; text-align: justify; font-size: 16px; color: {base_color};'
        f'{font_decl}">\n'
        f"{inner}\n"
        "</section>"
    )
    return full_html, issues


def build_preview_page(title: str, mode: str, article_html: str) -> str:
    escaped_title = html.escape(title)
    labels = {
        "editorial": "海荔期刊体 (editorial · 固定样式)",
        "refined": "优化兼容版 (refined)",
        "original": "1:1 原版复刻 (29篇实测)",
    }
    frame_pad = "24px 0px 36px" if mode == "editorial" else "24px 16px 36px"
    hdr_pad = "0 22px 14px" if mode == "editorial" else "0 2px 14px"
    mode_label = labels[mode]
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <meta name="referrer" content="no-referrer" />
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
    .toolbar .meta {{ display: flex; align-items: center; gap: 10px; }}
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
      color: #191919;
      margin: 0 0 8px;
    }}
    .wx-sub {{
      font-size: 12px;
      color: #8A8A8A;
      margin: 0;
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
      <p class="wx-sub"><strong id="wx-word-inline" style="color:#1E2E4F;">正文 -- 字</strong> · 海荔留学预览（默认 390px 手机宽度，复制时不含本标题栏）</p>
    </div>
    <div id="article-root">
{article_html}
    </div>
  </div>

  <div id="toast">已复制</div>

  <script>
    function countBodyWords() {{
      const root = document.getElementById('article-root');
      if (!root) return;
      let txt = root.innerText || '';
      ['滑动查看更多', '* 学员案例均为真实案例，已获得学生本人授权展示 *', '@注：本文部分内容来自于网络素材，如侵删', '注：文中配图均已标注来源；部分政策与榜单口径以各官方最新发布为准。', '← 左右滑动查看全部录取捷报 →', '← 左右滑动查看全部录取院校 →', '如希望结合孩子当前背景梳理四年路径，可参考以下录取案例并联系顾问'].forEach(s => {{ txt = txt.split(s).join(' '); }});
      txt = txt.replace(/[■—]\s*（?图片来源：[^）]+）?/g, ' ');
      const cjk = (txt.match(/[\u4e00-\u9fff]/g) || []).length;
      const en = (txt.match(/[A-Za-z0-9]+(?:[./%-][A-Za-z0-9]+)*%?/g) || []).length;
      const total = cjk + en;
      const mins = Math.max(1, Math.ceil(total / 420));
      const b1 = document.getElementById('word-badge');
      const b2 = document.getElementById('wx-word-inline');
      if (b1) b1.textContent = `正文 ${{total}} 字（约 ${{mins}} 分钟）`;
      if (b2) b2.textContent = `正文 ${{total}} 字（中文 ${{cjk}} 字）`;
    }}
    document.addEventListener('DOMContentLoaded', countBodyWords);
    document.addEventListener('input', countBodyWords);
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
      node.setAttribute('contenteditable', editing ? 'false' : 'true');
      btn.classList.toggle('active', !editing);
      btn.textContent = editing ? '开启直接编辑' : '完成编辑';
      showToast(editing ? '已退出编辑模式' : '已开启编辑：直接点击任意文字或空行即可输入');
    }}
    async function copyRich() {{
      const node = document.getElementById('article-root');
      try {{
        const htmlBlob = new Blob([node.innerHTML], {{ type: 'text/html' }});
        const textBlob = new Blob([node.innerText], {{ type: 'text/plain' }});
        await navigator.clipboard.write([
          new ClipboardItem({{ 'text/html': htmlBlob, 'text/plain': textBlob }})
        ]);
        showToast('富文本已复制，可直接粘进公众号后台');
      }} catch (err) {{
        const range = document.createRange();
        range.selectNodeContents(node);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        document.execCommand('copy');
        sel.removeAllRanges();
        showToast('已用兼容模式复制富文本');
      }}
    }}
    async function copySource() {{
      const raw = document.getElementById('article-root').innerHTML.trim();
      try {{
        await navigator.clipboard.writeText(raw);
        showToast('HTML 源码已复制');
      }} catch (err) {{
        const ta = document.createElement('textarea');
        ta.value = raw;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        showToast('HTML 源码已复制（兼容模式）');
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
        help="默认 original（1:1 复刻 29 篇实测原版规范）",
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
