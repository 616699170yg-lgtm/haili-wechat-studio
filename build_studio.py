#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
海荔留学 · 本地版秀米（公众号图文工作台）生成器

扫描 articles/*.json，自动为每篇文章预编译：
  1) 1:1 原版（29 篇实测参数 + 单行 Offer 轮播）
  2) 海荔期刊体（升级版）
并打包成一个零依赖、可离线双击或部署 GitHub Pages 的工作台网页：
  海荔公众号图文工作台.html（同时同步输出 index.html 供 GitHub Pages 部署）

以后每天新增一篇 articles/YYYY-MM-DD-slug.json，只需跑一行：
  python3 build_studio.py
即可自动置顶更新工作台（并同步刷新对应 outputs/<slug>/ 下的独立交付文件）。
"""

from __future__ import annotations

from datetime import date
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
ARTICLES_DIR = ROOT / "articles"
OUTPUTS_DIR = ROOT / "outputs"
BLOCKS_PATH = ROOT / "template_blocks.json"
STUDIO_OUT = ROOT / "海荔公众号图文工作台.html"
INDEX_OUT = ROOT / "index.html"

sys.path.insert(0, str(ROOT))
import build as article_builder  # noqa: E402


def _collect_prose(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        if obj.get("type") == "image":
            return out
        for k, v in obj.items():
            if k in ("type", "src", "cover", "theme", "number", "num", "align"):
                continue
            out.extend(_collect_prose(v))
    elif isinstance(obj, list):
        for item in obj:
            out.extend(_collect_prose(item))
    elif isinstance(obj, str):
        s = re.sub(r"[=*_]+", "", obj)
        out.append(s)
    return out


def count_cjk_words(article: dict[str, Any]) -> tuple[int, int]:
    pieces = [re.sub(r"[=*_]+", "", str(article.get("hook", "")))] + _collect_prose(article.get("blocks", []))
    text = " ".join(pieces)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    en_num = len(re.findall(r"[A-Za-z0-9]+(?:[./%-][A-Za-z0-9]+)*%?", text))
    return cjk + en_num, cjk


def extract_cover_url(article: dict[str, Any], cfg: dict[str, Any]) -> str:
    if article.get("cover"):
        return str(article["cover"])
    for b in article.get("blocks", []):
        if b.get("type") == "image" and str(b.get("src", "")).startswith("https://"):
            return b["src"]
    return cfg["assets"]["opening_gif"]["url"]


def count_body_images(article: dict[str, Any]) -> int:
    return sum(1 for b in article.get("blocks", []) if b.get("type") == "image" and b.get("src"))


def infer_date(path: Path, article: dict[str, Any]) -> str:
    if article.get("date"):
        return str(article["date"])
    m = re.match(r"(\d{4}-\d{2}-\d{2})", path.stem)
    return m.group(1) if m else "2026-12-22"


def short_slug_name(title: str) -> str:
    cleaned = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]+", "", title)
    return cleaned[:12] or "文章"


def strip_for_search(article: dict[str, Any]) -> str:
    raw = " ".join(
        [
            article.get("title", ""),
            article.get("hook", ""),
            article.get("category", ""),
            json.dumps(article.get("blocks", []), ensure_ascii=False),
        ]
    )
    raw = re.sub(r"https?://\S+", " ", raw)
    raw = re.sub(r'[{}\[\]"]+', " ", raw)
    return re.sub(r"\s+", " ", raw)[:3500]


def safe_json_for_script(obj: Any) -> str:
    # 防止正文里出现 </script> 意外闭合标签
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def build_studio() -> None:
    cfg = json.loads(BLOCKS_PATH.read_text(encoding="utf-8"))
    article_files = sorted(ARTICLES_DIR.glob("*.json"), reverse=True)

    records: list[dict[str, Any]] = []
    for path in article_files:
        art = json.loads(path.read_text(encoding="utf-8"))
        date_str = infer_date(path, art)
        title = art.get("title") or path.stem
        slug = path.stem

        orig_html, _ = article_builder.build_article_html(art, cfg, "original")
        ed_html, ed_issues = article_builder.build_article_html(art, cfg, "editorial")
        if ed_issues:
            # 仅提醒，不阻断工作台；原版模式是默认基准
            print(f"[WARN] editorial lint on {path.name}: {ed_issues}", file=sys.stderr)

        # 同步生成单篇独立可发 HTML（默认 1:1 原版）
        out_dir = OUTPUTS_DIR / slug
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "article_inline.html").write_text(orig_html, encoding="utf-8")
        standalone_preview = article_builder.build_preview_page(title, "original", orig_html)
        (out_dir / "preview.html").write_text(standalone_preview, encoding="utf-8")

        total_words, cjk_only = count_cjk_words(art)
        records.append(
            {
                "id": slug,
                "date": date_str,
                "dateCompact": date_str.replace("-", ""),
                "title": title,
                "shortName": short_slug_name(title),
                "category": art.get("category", "未分类"),
                "statusDefault": art.get("status", "todo"),
                "hook": art.get("hook", ""),
                "cover": extract_cover_url(art, cfg),
                "wordCount": total_words,
                "cjkCount": cjk_only,
                "bodyImages": count_body_images(art),
                "searchText": strip_for_search(art),
                "htmlOriginal": orig_html,
                "htmlEditorial": ed_html,
                "revOriginal": hashlib.sha1(orig_html.encode("utf-8")).hexdigest()[:10],
                "revEditorial": hashlib.sha1(ed_html.encode("utf-8")).hexdigest()[:10],
                "hasEditorialWarn": bool(ed_issues),
                "relPath": f"outputs/{slug}/preview.html",
            }
        )

    records.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    data_payload = {
        "updatedAt": date.today().isoformat(),
        "brand": "海荔留学",
        "articleCount": len(records),
        "originalAuditedCount": 29,
        "articles": records,
        "specRows": [
            ["字体 (font-family)", "29/29 无显式字体（系统默认无衬线，无 Georgia）"],
            ["根容器", "16px / #3e3e3e / justify / letter-spacing: 0px"],
            ["正文排版", "line-height: 2 / letter-spacing: 0.5px / padding: 0px 2px"],
            ["段间距机制", "每段 margin:0; padding:0; 段间 1 个空 <p>（实测 32px）"],
            ["开头金句", "紧接片头 GIF 下方，居中 #32436f 加粗 16px"],
            ["章节号 01–05", "原版雪碧图 / 独立 PNG + 20px #32436f 加粗标题"],
            ["重点强调", "#32436f 加粗 + 2px #ffca00 虚线/波浪下划线"],
            ["结尾固定 8 件套", "2026捷报 + 单行 10 张 Offer 轮播 + SVG 箭头 + 成功案例 + 授权 + 二维码名片 + 免责"],
        ],
        "assets": [
            ["固定片头 GIF", cfg["assets"]["opening_gif"]["url"]],
            ["章节图 01–04 源", "https://img.xiumi.us/xmi/ua/3alkz/i/681dc0a090730dde1068946728f0da8c-sz_311555.png"],
            ["章节图 05 独立 PNG", cfg["assets"]["section_numbers"]["05"]["url"]],
            ["2026 录取捷报标题", cfg["assets"]["offer_header"]["url"]],
            ["轮播左右箭头 SVG", cfg["assets"]["arrow_svg"]["url"]],
            ["成功案例标题", cfg["assets"]["case_header"]["url"]],
            ["四大服务+学员案例长图", cfg["assets"]["case_card_long"]["url"]],
            ["企微二维码+品牌名片", cfg["assets"]["qr_footer_long"]["url"]],
        ],
    }

    page = render_studio_html(data_payload)
    STUDIO_OUT.write_text(page, encoding="utf-8")
    INDEX_OUT.write_text(page, encoding="utf-8")
    print(f"OK STUDIO -> {STUDIO_OUT} & {INDEX_OUT} ({len(page.encode('utf-8'))} bytes, {len(records)} articles)")


def render_studio_html(data: dict[str, Any]) -> str:
    data_json = safe_json_for_script(data)
    font_stack = (
        '-apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB", '
        '"Microsoft YaHei", "Helvetica Neue", Arial, sans-serif'
    )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <meta name="referrer" content="no-referrer" />
  <title>海荔留学 · 公众号图文工作台</title>
  <style>
    :root {{
      --bg: #F4F2EE;
      --surface: #FFFFFF;
      --navy: #1E2E4F;
      --slate: #32436F;
      --gold: #C9A770;
      --gold-dark: #8B6B2F;
      --text: #22262E;
      --muted: #7C828E;
      --border: #E6E2DA;
      --shadow: 0 2px 12px rgba(30, 46, 79, 0.06);
      --shadow-hover: 0 10px 28px rgba(30, 46, 79, 0.12);
    }}
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; padding: 0; background: var(--bg); color: var(--text); font-family: {font_stack}; }}
    button, input {{ font-family: inherit; }}

    /* Top Header */
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 40;
      background: #1E2E4F;
      color: #FFFFFF;
      border-bottom: 2px solid var(--gold);
      box-shadow: 0 2px 14px rgba(30, 46, 79, 0.16);
    }}
    .topbar-inner {{
      max-width: 1220px;
      margin: 0 auto;
      padding: 12px 20px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .brand {{ display: flex; align-items: center; gap: 10px; }}
    .brand-mark {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 34px;
      height: 34px;
      border-radius: 6px;
      background: var(--gold);
      color: var(--navy);
      font-weight: 800;
      font-size: 14px;
      letter-spacing: 0.5px;
    }}
    .brand-title {{ font-size: 16px; font-weight: 700; letter-spacing: 0.02em; }}
    .brand-sub {{ font-size: 11px; color: #C6CFDF; margin-top: 1px; }}

    .top-actions {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
    .search-box {{
      width: 240px;
      max-width: 100%;
      padding: 7px 12px;
      border-radius: 6px;
      border: 1px solid rgba(255,255,255,0.22);
      background: rgba(255,255,255,0.10);
      color: #fff;
      font-size: 13px;
      outline: none;
    }}
    .search-box::placeholder {{ color: rgba(255,255,255,0.62); }}
    .search-box:focus {{ border-color: var(--gold); background: rgba(255,255,255,0.16); }}
    .btn {{
      border: 1px solid rgba(255,255,255,0.24);
      background: rgba(255,255,255,0.10);
      color: #fff;
      padding: 7px 13px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 12px;
      font-weight: 600;
      transition: all 0.15s ease;
      white-space: nowrap;
    }}
    .btn:hover {{ background: rgba(255,255,255,0.20); }}
    .btn-gold {{
      background: var(--gold);
      border-color: var(--gold);
      color: var(--navy);
    }}
    .btn-gold:hover {{ opacity: 0.92; background: var(--gold); }}
    .btn-light {{
      background: #FFFFFF;
      color: var(--navy);
      border-color: var(--border);
    }}
    .btn-light:hover {{ background: #F8F6F2; }}
    .btn-light.active {{
      background: var(--navy);
      color: #FFFFFF;
      border-color: var(--navy);
    }}

    /* Main Container */
    .container {{
      max-width: 1220px;
      margin: 0 auto;
      padding: 22px 20px 64px;
    }}
    .kpi-strip {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }}
    .kpi {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 13px 16px;
      box-shadow: var(--shadow);
    }}
    .kpi-label {{ font-size: 12px; color: var(--muted); }}
    .kpi-val {{ font-size: 22px; font-weight: 800; color: var(--navy); margin-top: 4px; }}
    .kpi-note {{ font-size: 11px; color: var(--gold-dark); margin-top: 2px; }}

    .filter-bar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 18px;
    }}
    .pills {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .pill {{
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 13px;
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    .pill:hover {{ border-color: var(--gold); }}
    .pill.active {{
      background: var(--navy);
      color: #FFFFFF;
      border-color: var(--navy);
      font-weight: 600;
    }}
    .hint-text {{ font-size: 12px; color: var(--muted); }}

    /* Grid */
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
      gap: 18px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      overflow: hidden;
      box-shadow: var(--shadow);
      display: flex;
      flex-direction: column;
      cursor: pointer;
      transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
    }}
    .card:hover {{
      transform: translateY(-2px);
      box-shadow: var(--shadow-hover);
      border-color: var(--gold);
    }}
    .thumb-wrap {{
      position: relative;
      width: 100%;
      aspect-ratio: 16 / 10;
      background: #E9E6DF;
      overflow: hidden;
    }}
    .thumb-wrap img {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }}
    .thumb-badges {{
      position: absolute;
      top: 10px;
      left: 10px;
      right: 10px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      pointer-events: none;
    }}
    .tag {{
      display: inline-block;
      padding: 3px 9px;
      border-radius: 4px;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.04em;
    }}
    .tag-cat {{ background: rgba(30, 46, 79, 0.88); color: #FFFFFF; }}
    .tag-todo {{ background: #FDF0D8; color: var(--gold-dark); border: 1px solid #E8D5AE; }}
    .tag-done {{ background: #E6F2EC; color: #246347; border: 1px solid #BFE0D0; }}

    .card-body {{
      padding: 14px 16px 12px;
      display: flex;
      flex-direction: column;
      flex: 1;
    }}
    .card-meta {{
      font-size: 12px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 8px;
    }}
    .card-title {{
      font-size: 16px;
      font-weight: 700;
      line-height: 1.48;
      color: var(--navy);
      margin: 0 0 8px;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }}
    .card-hook {{
      font-size: 13px;
      line-height: 1.6;
      color: #5C626E;
      margin: 0 0 14px;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
      flex: 1;
    }}
    .card-foot {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      padding-top: 10px;
      border-top: 1px solid #F1EFEA;
    }}
    .card-link {{ font-size: 12px; font-weight: 700; color: var(--slate); }}
    .card-actions {{ display: flex; gap: 6px; }}
    .mini-btn {{
      border: 1px solid var(--border);
      background: #FAF9F6;
      color: var(--navy);
      padding: 4px 10px;
      border-radius: 5px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}
    .mini-btn:hover {{ border-color: var(--gold); background: #FDF7EC; }}
    .mini-btn.primary {{ background: var(--navy); border-color: var(--navy); color: #fff; }}
    .mini-btn.primary:hover {{ opacity: 0.92; }}

    .empty-state {{
      background: var(--surface);
      border: 1px dashed var(--border);
      border-radius: 8px;
      padding: 48px 20px;
      text-align: center;
      color: var(--muted);
      font-size: 14px;
    }}

    /* Placeholder Future Card */
    .add-slot {{
      background: transparent;
      border: 1.5px dashed #CFC9BC;
      border-radius: 8px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 28px 20px;
      color: var(--muted);
      min-height: 290px;
    }}
    .add-slot strong {{ color: var(--navy); font-size: 15px; margin-bottom: 6px; }}
    .add-slot p {{ font-size: 12px; line-height: 1.7; margin: 0; max-width: 240px; }}

    /* Detail View Overlay */
    .detail-overlay {{
      display: none;
      position: fixed;
      inset: 0;
      z-index: 60;
      background: var(--bg);
      overflow-y: auto;
    }}
    .detail-overlay.open {{ display: block; }}
    .detail-bar {{
      position: sticky;
      top: 0;
      z-index: 70;
      background: var(--navy);
      color: #fff;
      border-bottom: 2px solid var(--gold);
      padding: 10px 18px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }}
    .detail-left, .detail-right {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 7px;
    }}
    .seg {{
      display: inline-flex;
      border: 1px solid rgba(255,255,255,0.24);
      border-radius: 6px;
      overflow: hidden;
    }}
    .seg button {{
      border: 0;
      background: transparent;
      color: rgba(255,255,255,0.82);
      padding: 6px 10px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}
    .seg button.active {{
      background: #FFFFFF;
      color: var(--navy);
    }}
    .detail-stage {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 24px 16px 64px;
      display: flex;
      justify-content: center;
      align-items: flex-start;
      gap: 24px;
      flex-wrap: wrap;
    }}
    .phone-frame {{
      width: 100%;
      max-width: 390px;
      background: #FFFFFF;
      padding: 24px 16px 36px;
      border-radius: 8px;
      box-shadow: 0 8px 30px rgba(30, 46, 79, 0.10);
      transition: max-width 0.2s ease, padding 0.2s ease;
    }}
    .phone-frame.desktop {{ max-width: 718px; }}
    .phone-frame.editorial-pad {{ padding: 24px 0px 36px; }}
    .wx-header {{
      padding: 0 2px 14px;
      border-bottom: 1px solid #F0ECE5;
      margin-bottom: 12px;
    }}
    .phone-frame.editorial-pad .wx-header {{ padding: 0 22px 14px; }}
    .wx-title {{
      font-size: 20px;
      font-weight: 700;
      line-height: 1.45;
      color: #191919;
      margin: 0 0 8px;
    }}
    .wx-sub {{ font-size: 12px; color: #8A8A8A; margin: 0; }}
    .wx-word-bar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      margin: 0 0 8px;
      padding: 6px 10px;
      background: #F6F4EF;
      border: 1px solid #E5DFD3;
      border-radius: 5px;
      font-size: 12px;
      color: #4A5160;
    }}
    .wx-word-bar strong {{ color: var(--navy); font-weight: 700; }}
    .word-pill {{
      display: inline-flex;
      align-items: center;
      padding: 2px 8px;
      border-radius: 4px;
      background: #EEF2F8;
      color: var(--navy);
      font-weight: 700;
      font-size: 12px;
    }}
    .top-word-pill {{
      display: inline-flex;
      align-items: center;
      padding: 5px 10px;
      border-radius: 6px;
      background: rgba(255, 255, 255, 0.12);
      border: 1px solid rgba(201, 167, 112, 0.65);
      color: #FDF0D8;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }}
    #detail-content[contenteditable="true"] {{
      outline: 2px dashed var(--gold);
      outline-offset: 2px;
    }}
    /* Rich-text Formatting & Inspector Bar */
    .fmt-bar {{
      display: none;
      position: sticky;
      top: 52px;
      z-index: 68;
      background: #FFFFFF;
      border-bottom: 1px solid var(--border);
      box-shadow: 0 4px 16px rgba(30, 46, 79, 0.08);
      padding: 8px 16px 7px;
    }}
    .fmt-bar.open {{ display: block; }}
    .fmt-inner {{
      max-width: 1120px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    .fmt-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 5px;
    }}
    .fmt-sep {{
      width: 1px;
      height: 18px;
      background: var(--border);
      margin: 0 3px;
    }}
    .fmt-sel {{
      height: 28px;
      padding: 0 6px;
      border: 1px solid #D6D1C7;
      border-radius: 4px;
      background: #FAF9F6;
      color: var(--text);
      font-size: 12px;
      cursor: pointer;
    }}
    .fmt-btn {{
      height: 28px;
      min-width: 28px;
      padding: 0 8px;
      border: 1px solid #D6D1C7;
      border-radius: 4px;
      background: #FFFFFF;
      color: var(--text);
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 3px;
      white-space: nowrap;
    }}
    .fmt-btn:hover {{ border-color: var(--gold); background: #FDF8EE; }}
    .fmt-btn.active {{
      background: var(--navy);
      border-color: var(--navy);
      color: #FFFFFF;
    }}
    .fmt-swatch {{
      width: 20px;
      height: 20px;
      border-radius: 4px;
      border: 1px solid rgba(0,0,0,0.18);
      cursor: pointer;
      padding: 0;
      display: inline-block;
    }}
    .fmt-swatch:hover {{ transform: scale(1.12); }}
    .fmt-color-pick {{
      width: 24px;
      height: 24px;
      padding: 0;
      border: 1px solid #D6D1C7;
      border-radius: 4px;
      background: none;
      cursor: pointer;
    }}
    .fmt-label {{ font-size: 11px; color: var(--muted); margin-left: 2px; }}
    .fmt-readout {{
      font-size: 12px;
      color: var(--slate);
      background: #F6F4EF;
      border: 1px solid #EAE5DC;
      border-radius: 4px;
      padding: 4px 10px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
    }}
    .fmt-readout strong {{ color: var(--navy); }}
    .fmt-chip {{
      display: inline-block;
      padding: 1px 6px;
      border-radius: 3px;
      background: #FFFFFF;
      border: 1px solid #E2DDD3;
      font-size: 11px;
      color: var(--navy);
    }}
    @media (max-width: 600px) {{
      .fmt-bar {{ position: static; }}
    }}
    #detail-edit-btn {{
      padding: 9px 18px;
      font-size: 14px;
      font-weight: 700;
      letter-spacing: 0.02em;
      background: #2B406C;
      border: 1.5px solid #C9A770;
      color: #FFFFFF;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.16);
    }}
    #detail-edit-btn:hover {{
      background: #365083;
      border-color: #E5C98E;
    }}
    #detail-edit-btn.editing-on {{
      background: #FFFFFF;
      color: #1A2742;
      border-color: #C9A770;
    }}
    #detail-content.drop-active {{
      outline: 2.5px dashed #2E6FBF;
      outline-offset: 4px;
      background: rgba(46, 111, 191, 0.03);
    }}
    .drop-banner {{
      display: none;
      position: fixed;
      top: 66px;
      left: 50%;
      transform: translateX(-50%);
      z-index: 95;
      background: rgba(30, 46, 79, 0.96);
      color: #fff;
      border: 1px solid var(--gold);
      padding: 8px 18px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 600;
      pointer-events: none;
      box-shadow: 0 6px 20px rgba(0,0,0,0.2);
    }}
    .drop-banner.show {{ display: block; }}

    .side-panel {{
      width: 260px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 16px;
      box-shadow: var(--shadow);
      position: sticky;
      top: 72px;
      font-size: 13px;
    }}
    .side-panel h3 {{
      margin: 0 0 12px;
      font-size: 14px;
      color: var(--navy);
      padding-bottom: 8px;
      border-bottom: 1px solid #F0ECE5;
    }}
    .info-row {{
      display: flex;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 8px;
      font-size: 12px;
    }}
    .info-row span:first-child {{ color: var(--muted); }}
    .info-row strong {{ color: var(--navy); }}
    .side-actions {{
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-top: 14px;
    }}
    .side-tip {{
      margin-top: 14px;
      padding: 10px;
      border-radius: 6px;
      background: #F8F5EF;
      color: #635B4D;
      font-size: 12px;
      line-height: 1.65;
    }}

    /* Spec Modal */
    .modal-backdrop {{
      display: none;
      position: fixed;
      inset: 0;
      z-index: 90;
      background: rgba(20, 28, 44, 0.56);
      align-items: center;
      justify-content: center;
      padding: 20px;
    }}
    .modal-backdrop.open {{ display: flex; }}
    .modal {{
      width: 100%;
      max-width: 780px;
      max-height: 86vh;
      overflow-y: auto;
      background: #fff;
      border-radius: 10px;
      box-shadow: 0 18px 48px rgba(0,0,0,0.22);
      padding: 22px 24px 24px;
    }}
    .modal-head {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 16px;
    }}
    .modal-head h2 {{ margin: 0; font-size: 17px; color: var(--navy); }}
    .spec-table {{
      width: 100%;
      border-collapse: collapse;
      margin-bottom: 18px;
      font-size: 13px;
    }}
    .spec-table th, .spec-table td {{
      padding: 9px 10px;
      border: 1px solid var(--border);
      text-align: left;
      vertical-align: top;
      line-height: 1.6;
    }}
    .spec-table th {{ background: #F6F4EF; color: var(--navy); width: 28%; }}
    .asset-url {{
      word-break: break-all;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px;
      color: var(--slate);
    }}

    #toast {{
      position: fixed;
      bottom: 24px;
      left: 50%;
      transform: translateX(-50%);
      z-index: 120;
      background: rgba(30, 46, 79, 0.95);
      color: #fff;
      padding: 9px 18px;
      border-radius: 999px;
      font-size: 13px;
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.18s ease;
    }}
    #toast.show {{ opacity: 1; }}

    @media (max-width: 1050px) {{
      .side-panel {{ width: 100%; max-width: 718px; position: static; }}
    }}
    @media (max-width: 600px) {{
      .detail-bar {{ position: static; }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <span class="brand-mark">HL.</span>
        <div>
          <div class="brand-title">海荔留学 · 公众号图文工作台</div>
          <div class="brand-sub">海荔专属图文库 · 29 篇原版实测规范 · 在线访问 & 代码自动更新</div>
        </div>
      </div>
      <div class="top-actions">
        <input id="search-input" class="search-box" type="search" placeholder="搜标题 / 正文关键词..." />
        <button class="btn" onclick="openSpec()">原版规范速查</button>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="kpi-strip" id="kpi-strip"></section>

    <div class="filter-bar">
      <div class="pills" id="filter-pills"></div>
      <div class="hint-text">点任意卡片看全文排版详情 · 默认 1:1 原版参数（单行 Offer 轮播）</div>
    </div>

    <section class="grid" id="card-grid"></section>
  </main>

  <!-- Detail Reader Overlay -->
  <div class="detail-overlay" id="detail-overlay" role="dialog" aria-modal="true">
    <div class="detail-bar">
      <div class="detail-left">
        <button class="btn" onclick="closeDetail()">← 返回我的图文</button>
        <div class="seg" aria-label="排版样式切换">
          <button id="style-orig-btn" class="active" onclick="setStyleMode('original')">1:1 原版（29篇实测）</button>
          <button id="style-ed-btn" onclick="setStyleMode('editorial')">海荔期刊体</button>
        </div>
        <div class="seg" aria-label="视口宽度切换">
          <button id="vp-mobile-btn" class="active" onclick="setViewport('mobile')">手机 390px</button>
          <button id="vp-desktop-btn" onclick="setViewport('desktop')">宽屏 718px</button>
        </div>
        <span class="top-word-pill" id="top-word-pill" title="正文字数（不含固定片尾案例免责字样，编辑时实时更新）">正文 -- 字</span>
      </div>
      <div class="detail-right">
        <button class="btn" id="detail-edit-btn" onclick="toggleEdit()">开启直接编辑</button>
        <button class="btn" id="detail-reset-btn" style="display:none;" onclick="resetCurrentEdit()">还原 AI 原稿</button>
        <button class="btn" onclick="downloadStandalone()">下载单篇 .html</button>
        <button class="btn btn-gold" onclick="copyDetailRich()">一键复制富文本（粘进公众号）</button>
      </div>
    </div>

    <div class="fmt-bar" id="fmt-bar" aria-label="文字格式工具栏">
      <div class="fmt-inner">
        <div class="fmt-row">
          <button class="fmt-btn" title="撤销" onmousedown="event.preventDefault(); execFmt('undo')">↩</button>
          <button class="fmt-btn" title="重做" onmousedown="event.preventDefault(); execFmt('redo')">↪</button>
          <span class="fmt-sep"></span>

          <select id="fmt-font" class="fmt-sel" title="字体" onchange="applyFont(this.value)">
            <option value="">默认无衬线（原版）</option>
            <option value="'PingFang SC', 'Hiragino Sans GB', sans-serif">苹方</option>
            <option value="'Microsoft YaHei', sans-serif">微软雅黑</option>
            <option value="'Songti SC', Georgia, serif">宋体 / 衬线</option>
            <option value="'Kaiti SC', STKaiti, KaiTi, serif">楷体</option>
            <option value="'Heiti SC', SimHei, sans-serif">黑体</option>
            <option value="Georgia, 'Times New Roman', serif">Georgia 英文衬线</option>
          </select>

          <select id="fmt-size" class="fmt-sel" title="字号" onchange="applySize(this.value)">
            <option value="12px">12px</option>
            <option value="13px">13px</option>
            <option value="14px">14px</option>
            <option value="15px">15px</option>
            <option value="16px" selected>16px（原版）</option>
            <option value="17px">17px</option>
            <option value="18px">18px</option>
            <option value="20px">20px（标题）</option>
            <option value="22px">22px</option>
            <option value="24px">24px</option>
          </select>

          <span class="fmt-sep"></span>
          <button class="fmt-btn" id="btn-bold" title="加粗" onmousedown="event.preventDefault(); execFmt('bold')"><strong>B</strong></button>
          <button class="fmt-btn" id="btn-italic" title="斜体" onmousedown="event.preventDefault(); execFmt('italic')"><em>I</em></button>
          <button class="fmt-btn" id="btn-underline" title="下划线" onmousedown="event.preventDefault(); execFmt('underline')"><u>U</u></button>
          <button class="fmt-btn" id="btn-strike" title="删除线" onmousedown="event.preventDefault(); execFmt('strikeThrough')"><s>S</s></button>

          <span class="fmt-sep"></span>
          <button class="fmt-btn" id="btn-hl-dash" title="海荔深蓝加粗 + 黄虚线" onmousedown="event.preventDefault(); applyPreset('dashed')" style="color:#32436f;border-bottom:2px dashed #ffca00;">黄虚线</button>
          <button class="fmt-btn" id="btn-hl-wave" title="海荔深蓝加粗 + 黄波浪" onmousedown="event.preventDefault(); applyPreset('wavy')" style="color:#32436f;text-decoration:underline wavy #ffca00;text-underline-offset:3px;">黄波浪</button>
          <button class="fmt-btn" id="btn-hl-gold" title="期刊淡金底高亮" onmousedown="event.preventDefault(); applyPreset('goldbg')" style="background:#FDF0D8;color:#2C2C2C;">淡金底</button>

          <span class="fmt-sep"></span>
          <span class="fmt-label">字色</span>
          <button class="fmt-swatch" style="background:#3e3e3e" title="正文灰 #3e3e3e" onmousedown="event.preventDefault(); applyColor('#3e3e3e')"></button>
          <button class="fmt-swatch" style="background:#32436f" title="海荔蓝 #32436f" onmousedown="event.preventDefault(); applyColor('#32436f')"></button>
          <button class="fmt-swatch" style="background:#1E2E4F" title="深海蓝 #1E2E4F" onmousedown="event.preventDefault(); applyColor('#1E2E4F')"></button>
          <button class="fmt-swatch" style="background:#8B6B2F" title="深金 #8B6B2F" onmousedown="event.preventDefault(); applyColor('#8B6B2F')"></button>
          <button class="fmt-swatch" style="background:#C9A770" title="香槟金 #C9A770" onmousedown="event.preventDefault(); applyColor('#C9A770')"></button>
          <button class="fmt-swatch" style="background:#ffca00" title="琥珀黄 #ffca00" onmousedown="event.preventDefault(); applyColor('#ffca00')"></button>
          <button class="fmt-swatch" style="background:#f84531" title="警示红 #f84531" onmousedown="event.preventDefault(); applyColor('#f84531')"></button>
          <button class="fmt-swatch" style="background:#8a8a8a" title="注释灰 #8a8a8a" onmousedown="event.preventDefault(); applyColor('#8a8a8a')"></button>
          <input type="color" id="fmt-color" class="fmt-color-pick" value="#32436f" title="自定义文字颜色" onfocus="pushFmtHistory()" oninput="applyColor(this.value, true)" onchange="applyColor(this.value, false)" />

          <span class="fmt-sep"></span>
          <span class="fmt-label">底色</span>
          <button class="fmt-swatch" style="background:#FDF0D8" title="淡金底 #FDF0D8" onmousedown="event.preventDefault(); applyBg('#FDF0D8')"></button>
          <button class="fmt-swatch" style="background:#f5f5f5" title="浅灰底 #f5f5f5" onmousedown="event.preventDefault(); applyBg('#f5f5f5')"></button>
          <button class="fmt-btn" title="清除背景底色" onmousedown="event.preventDefault(); applyBg('transparent')">无底</button>

          <span class="fmt-sep"></span>
          <select id="fmt-ls" class="fmt-sel" title="段落字间距" onchange="applyBlockProp('letterSpacing', this.value)">
            <option value="">字距</option>
            <option value="0px">0px</option>
            <option value="0.5px">0.5px（原版）</option>
            <option value="1px">1px</option>
            <option value="1.5px">1.5px</option>
            <option value="2px">2px</option>
          </select>
          <select id="fmt-lh" class="fmt-sel" title="段落行间距" onchange="applyBlockProp('lineHeight', this.value)">
            <option value="">行距</option>
            <option value="1.5">1.5</option>
            <option value="1.8">1.8</option>
            <option value="2">2（原版）</option>
            <option value="2.2">2.2</option>
            <option value="2.5">2.5</option>
          </select>

          <span class="fmt-sep"></span>
          <button class="fmt-btn" id="btn-align-left" title="左对齐" onmousedown="event.preventDefault(); applyBlockProp('textAlign','left')">左</button>
          <button class="fmt-btn" id="btn-align-center" title="居中" onmousedown="event.preventDefault(); applyBlockProp('textAlign','center')">中</button>
          <button class="fmt-btn" id="btn-align-right" title="右对齐" onmousedown="event.preventDefault(); applyBlockProp('textAlign','right')">右</button>
          <button class="fmt-btn" id="btn-align-justify" title="两端对齐" onmousedown="event.preventDefault(); applyBlockProp('textAlign','justify')">齐</button>

          <span class="fmt-sep"></span>
          <button class="fmt-btn" title="清除选中文字格式" onmousedown="event.preventDefault(); clearInlineFormat()">清除格式</button>
        </div>

        <div class="fmt-readout" id="fmt-readout">
          <strong>当前格式：</strong><span class="fmt-chip">点击或选中正文任意文字，实时显示字号 / 字体 / 颜色 / 字距 / 行距</span>
        </div>
      </div>
    </div>

    <div id="sync-banner" style="display:none;max-width:740px;margin:14px auto -8px;padding:10px 14px;border-radius:6px;background:#FDF0D8;border:1px solid #E4CD9E;color:#6E5320;font-size:13px;align-items:center;justify-content:space-between;gap:12px;">
      <span>提示：检测到你在浏览器里手动改过文字，但 AI 已更新了本篇底稿。</span>
      <button class="mini-btn primary" onclick="resetCurrentEdit()">切换为最新 AI 版</button>
    </div>

    <div class="detail-stage">
      <div class="phone-frame" id="phone-frame">
        <div class="wx-header">
          <h1 class="wx-title" id="detail-title"></h1>
          <div class="wx-word-bar" id="detail-word-bar"></div>
          <p class="wx-sub" id="detail-sub"></p>
        </div>
        <div id="detail-content"></div>
      </div>

      <aside class="side-panel">
        <h3>本篇信息与操作</h3>
        <div class="info-row"><span>发布日期</span><strong id="info-date"></strong></div>
        <div class="info-row"><span>结构分类</span><strong id="info-cat"></strong></div>
        <div class="info-row"><span>正文字数</span><strong id="info-words"></strong></div>
        <div class="info-row"><span>含标点字符</span><strong id="info-chars"></strong></div>
        <div class="info-row"><span>正文配图</span><strong id="info-imgs"></strong></div>
        <div class="info-row"><span>当前状态</span><strong id="info-status"></strong></div>

        <div class="side-actions">
          <input type="file" id="img-file-input" accept="image/*" style="display:none;" />
          <button class="btn btn-light" onclick="document.getElementById('img-file-input').click()">插入本地图片（可直拖进正文）</button>
          <button class="btn btn-light" id="side-toggle-status" onclick="toggleCurrentStatus()">标记为已发布</button>
          <button class="btn btn-light" onclick="copyDetailTitle()">复制文章标题</button>
          <button class="btn btn-light" onclick="copyCoverUrl()">复制封面图链接</button>
          <button class="btn btn-light" onclick="copyDetailSource()">复制纯 HTML 源码</button>
        </div>

        <div class="side-tip">
          <strong>拖图小贴士：</strong><br />
          把图片直接拖到<strong>现有图片上</strong>可替换，拖到<strong>段落之间</strong>可插入（自动压到 ≤1080px）。预览与下载单文件都能带走；若要公众号 100% 稳识别，定稿图发我上传秀米图库换永久链接。<br /><br />
          <strong>发公众号 3 步：</strong><br />
          1. 点击上方 <strong>下载单篇 .html</strong> 发给发稿电脑；<br />
          2. 点「一键复制富文本」；<br />
          3. 粘进公众号后台正文区，标题单独填。<br /><br />
          <em>按 Esc 可快速返回列表。</em>
        </div>
      </aside>
    </div>
  </div>

  <!-- Spec Modal -->
  <div class="modal-backdrop" id="spec-modal" onclick="if(event.target===this) closeSpec()">
    <div class="modal">
      <div class="modal-head">
        <h2>原版秀米 29 篇实测排版规范 & 固定素材清单</h2>
        <button class="mini-btn" onclick="closeSpec()">关闭</button>
      </div>
      <table class="spec-table" id="spec-params-table"></table>
      <h3 style="font-size:14px;color:var(--navy);margin:14px 0 8px;">固定素材永久链接（img.xiumi.us）</h3>
      <table class="spec-table" id="spec-assets-table"></table>
    </div>
  </div>

  <div class="drop-banner" id="drop-banner">松开即可插入图片（拖到现有图片上直接替换）</div>
  <div id="toast">已复制</div>

  <script type="application/json" id="studio-data">{data_json}</script>
  <script>
    const STUDIO = JSON.parse(document.getElementById('studio-data').textContent);
    const STATUS_KEY = 'haili_wechat_studio_status_v1';
    const EDITS_KEY = 'haili_wechat_studio_edits_v1';
    const FILTERS = ['全部', '三大点', '四大点', '五大点', '待发布', '已发布'];

    let activeFilter = '全部';
    let searchQuery = '';
    let currentArticle = null;
    let currentStyle = 'original';
    let currentViewport = 'mobile';
    let saveTimer = null;

    function loadEdits() {{
      try {{ return JSON.parse(localStorage.getItem(EDITS_KEY) || '{{}}'); }}
      catch (e) {{ return {{}}; }}
    }}
    function saveEdits(map) {{
      try {{
        localStorage.setItem(EDITS_KEY, JSON.stringify(map));
        return true;
      }} catch (e) {{
        showToast('本地缓存已满（约5MB），图仍在页面里，请下载单篇 .html 或发我传图库');
        return false;
      }}
    }}
    function editKey(id, mode) {{ return `${{id}}::${{mode}}`; }}
    function getSavedEdit(art, mode) {{
      return loadEdits()[editKey(art.id, mode)] || null;
    }}
    function hasAnyEdit(art) {{
      const map = loadEdits();
      return Boolean(map[editKey(art.id, 'original')] || map[editKey(art.id, 'editorial')]);
    }}
    function currentRev(art, mode) {{
      return mode === 'original' ? art.revOriginal : art.revEditorial;
    }}
    function currentBaseHtml(art, mode) {{
      return mode === 'original' ? art.htmlOriginal : art.htmlEditorial;
    }}

    function loadStatuses() {{
      try {{ return JSON.parse(localStorage.getItem(STATUS_KEY) || '{{}}'); }}
      catch (e) {{ return {{}}; }}
    }}
    function saveStatuses(map) {{
      try {{ localStorage.setItem(STATUS_KEY, JSON.stringify(map)); }}
      catch (e) {{}}
    }}
    function getStatus(art) {{
      const map = loadStatuses();
      return map[art.id] || art.statusDefault || 'todo';
    }}
    function setStatus(id, val) {{
      const map = loadStatuses();
      map[id] = val;
      saveStatuses(map);
    }}

    function showToast(msg) {{
      const el = document.getElementById('toast');
      el.textContent = msg;
      el.classList.add('show');
      clearTimeout(showToast._t);
      showToast._t = setTimeout(() => el.classList.remove('show'), 2200);
    }}

    function escapeHtml(s) {{
      return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
    }}

    function renderKpis() {{
      const arts = STUDIO.articles;
      const done = arts.filter(a => getStatus(a) === 'done').length;
      const todo = arts.length - done;
      document.getElementById('kpi-strip').innerHTML = `
        <div class="kpi"><div class="kpi-label">工作台已入库</div><div class="kpi-val">${{arts.length}}</div><div class="kpi-note">每天新增自动置顶</div></div>
        <div class="kpi"><div class="kpi-label">待发布</div><div class="kpi-val">${{todo}}</div><div class="kpi-note">可点击卡片改状态</div></div>
        <div class="kpi"><div class="kpi-label">已发布</div><div class="kpi-val">${{done}}</div><div class="kpi-note">进度存在本机浏览器</div></div>
        <div class="kpi"><div class="kpi-label">原版实测基准</div><div class="kpi-val">${{STUDIO.originalAuditedCount}} 篇</div><div class="kpi-note">字号 16 / 行高 2 / 字距 0.5</div></div>
      `;
    }}

    function renderPills() {{
      const arts = STUDIO.articles;
      const countFor = (f) => {{
        if (f === '全部') return arts.length;
        if (f === '待发布') return arts.filter(a => getStatus(a) !== 'done').length;
        if (f === '已发布') return arts.filter(a => getStatus(a) === 'done').length;
        return arts.filter(a => a.category === f).length;
      }};
      document.getElementById('filter-pills').innerHTML = FILTERS.map(f =>
        `<button class="pill ${{activeFilter === f ? 'active' : ''}}" onclick="setFilter('${{f}}')">${{f}} <span style="opacity:0.75;font-weight:600;">${{countFor(f)}}</span></button>`
      ).join('');
    }}

    function setFilter(f) {{
      activeFilter = f;
      renderPills();
      renderGrid();
    }}

    function getFiltered() {{
      const q = searchQuery.trim().toLowerCase();
      return STUDIO.articles.filter(a => {{
        const st = getStatus(a);
        if (activeFilter === '待发布' && st !== 'todo') return false;
        if (activeFilter === '已发布' && st !== 'done') return false;
        if (['三大点','四大点','五大点'].includes(activeFilter) && a.category !== activeFilter) return false;
        if (q && !(a.searchText.toLowerCase().includes(q) || a.title.toLowerCase().includes(q))) return false;
        return true;
      }});
    }}

    function renderGrid() {{
      const list = getFiltered();
      const grid = document.getElementById('card-grid');
      if (!list.length) {{
        grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">没有匹配当前筛选条件的文章。</div>`;
        return;
      }}
      const cards = list.map(a => {{
        const st = getStatus(a);
        const stLabel = st === 'done' ? '已发布' : '待发布';
        const stCls = st === 'done' ? 'tag-done' : 'tag-todo';
        return `
          <article class="card" data-action="open" data-id="${{escapeHtml(a.id)}}">
            <div class="thumb-wrap">
              <img src="${{escapeHtml(a.cover)}}" alt="" loading="lazy" />
              <div class="thumb-badges">
                <span class="tag tag-cat">${{escapeHtml(a.category)}}</span>
                <span class="tag ${{stCls}}">${{stLabel}}</span>
              </div>
            </div>
            <div class="card-body">
              <div class="card-meta">
                <span>${{escapeHtml(a.date)}}${{hasAnyEdit(a) ? ` · <strong style="color:var(--gold-dark)">${{getSavedEdit(a,'original') && getSavedEdit(a,'editorial') ? '已手改' : (getSavedEdit(a,'editorial') ? '已手改(期刊)' : '已手改(原版)')}}</strong>` : ''}}</span>
                <span class="word-pill">共 ${{a.wordCount}} 字 · ${{a.bodyImages}} 图</span>
              </div>
              <h2 class="card-title">${{escapeHtml(a.title)}}</h2>
              <p class="card-hook">${{escapeHtml(a.hook)}}</p>
              <div class="card-foot">
                <span class="card-link">查看全文排版 →</span>
                <div class="card-actions">
                  <button class="mini-btn" data-action="toggle-status" data-id="${{escapeHtml(a.id)}}">${{st === 'done' ? '改待发' : '标已发'}}</button>
                  <button class="mini-btn primary" data-action="copy-rich" data-id="${{escapeHtml(a.id)}}">复制正文</button>
                </div>
              </div>
            </div>
          </article>
        `;
      }}).join('');
      const slot = `
        <div class="add-slot">
          <strong>每天新稿自动上线这里</strong>
          <p>把新选题发给我，写稿、无版权配图、上传图库、1:1 对齐排版后自动出现在网格最前面。</p>
        </div>
      `;
      grid.innerHTML = cards + (activeFilter === '全部' && !searchQuery.trim() ? slot : '');
    }}

    function quickToggleStatus(id) {{
      const art = STUDIO.articles.find(x => x.id === id);
      if (!art) return;
      const next = getStatus(art) === 'done' ? 'todo' : 'done';
      setStatus(id, next);
      renderKpis();
      renderPills();
      renderGrid();
      showToast(next === 'done' ? '已标记为已发布' : '已改为待发布');
    }}

    async function copyHtmlPayload(htmlStr, plainStr) {{
      try {{
        const htmlBlob = new Blob([htmlStr], {{ type: 'text/html' }});
        const textBlob = new Blob([plainStr], {{ type: 'text/plain' }});
        await navigator.clipboard.write([new ClipboardItem({{ 'text/html': htmlBlob, 'text/plain': textBlob }})]);
        showToast('富文本已复制，可直接粘进公众号后台');
      }} catch (err) {{
        const tmp = document.createElement('div');
        tmp.contentEditable = 'true';
        tmp.style.position = 'fixed';
        tmp.style.left = '-9999px';
        tmp.innerHTML = htmlStr;
        document.body.appendChild(tmp);
        const range = document.createRange();
        range.selectNodeContents(tmp);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        document.execCommand('copy');
        sel.removeAllRanges();
        document.body.removeChild(tmp);
        showToast('已用兼容模式复制富文本');
      }}
    }}

    async function copyPlainText(str, msg) {{
      try {{
        await navigator.clipboard.writeText(str);
        showToast(msg);
      }} catch (err) {{
        const ta = document.createElement('textarea');
        ta.value = str;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        showToast(msg);
      }}
    }}

    function quickCopyRich(id) {{
      const art = STUDIO.articles.find(x => x.id === id);
      if (!art) return;
      const savedOrig = getSavedEdit(art, 'original');
      const savedEd = getSavedEdit(art, 'editorial');
      let htmlStr = savedOrig ? savedOrig.html : art.htmlOriginal;
      let note = '';
      if (!savedOrig && savedEd) {{
        htmlStr = savedEd.html;
        note = '（已复制你手改的期刊体版本）';
      }}
      const tmp = document.createElement('div');
      tmp.innerHTML = htmlStr;
      copyHtmlPayload(htmlStr, tmp.innerText).then(() => {{
        if (note) showToast('富文本已复制 ' + note);
      }});
    }}

    function openDetail(id) {{
      const art = STUDIO.articles.find(x => x.id === id);
      if (!art) return;
      currentArticle = art;
      currentStyle = 'original';
      document.getElementById('detail-content').setAttribute('contenteditable', 'false');
      document.getElementById('detail-edit-btn').textContent = '开启直接编辑';
      document.getElementById('detail-edit-btn').classList.remove('btn-gold', 'editing-on');
      document.getElementById('fmt-bar').classList.remove('open');
      renderDetail();
      document.getElementById('detail-overlay').classList.add('open');
      document.body.style.overflow = 'hidden';
      document.getElementById('detail-overlay').scrollTop = 0;
    }}

    function closeDetail() {{
      if (currentArticle && document.getElementById('detail-content').getAttribute('contenteditable') === 'true') {{
        persistCurrentEdit();
      }}
      document.getElementById('fmt-bar').classList.remove('open');
      document.getElementById('detail-overlay').classList.remove('open');
      document.body.style.overflow = '';
      currentArticle = null;
      renderKpis();
      renderPills();
      renderGrid();
    }}

    function computeTextWordStats(rawText) {{
      let txt = String(rawText || '');
      [
        '滑动查看更多',
        '* 学员案例均为真实案例，已获得学生本人授权展示 *',
        '@注：本文部分内容来自于网络素材，如侵删',
        '注：文中配图均已标注来源；部分政策与榜单口径以各官方最新发布为准。',
        '← 左右滑动查看全部录取捷报 →',
        '← 左右滑动查看全部录取院校 →',
        '如希望结合孩子当前背景梳理四年路径，可参考以下录取案例并联系顾问',
      ].forEach(s => {{ txt = txt.split(s).join(' '); }});
      txt = txt.replace(/[■—]\s*（?图片来源：[^）]+）?/g, ' ');
      const cjk = (txt.match(/[\u4e00-\u9fff]/g) || []).length;
      const en = (txt.match(/[A-Za-z0-9]+(?:[./%-][A-Za-z0-9]+)*%?/g) || []).length;
      const total = cjk + en;
      const chars = txt.replace(/\s+/g, '').length;
      const mins = Math.max(1, Math.ceil(total / 420));
      return {{ total, cjk, en, chars, mins }};
    }}

    function refreshLiveWordCount() {{
      const root = document.getElementById('detail-content');
      if (!root || !currentArticle) return;
      const st = computeTextWordStats(root.innerText || '');
      const topPill = document.getElementById('top-word-pill');
      if (topPill) topPill.textContent = `正文 ${{st.total}} 字 · 约 ${{st.mins}} 分钟`;
      const bar = document.getElementById('detail-word-bar');
      if (bar) {{
        bar.innerHTML = `<span>正文字数：<strong>${{st.total}} 字</strong>（中文 ${{st.cjk}} 字）</span><span>·</span><span>结构：<strong>${{escapeHtml(currentArticle.category)}}</strong></span><span>·</span><span>预计阅读 <strong>${{st.mins}} 分钟</strong></span>`;
      }}
      const infoW = document.getElementById('info-words');
      if (infoW) infoW.textContent = `${{st.total}} 字（中文 ${{st.cjk}}）`;
      const infoC = document.getElementById('info-chars');
      if (infoC) infoC.textContent = `${{st.chars}} 字符`;
    }}

    function renderDetail() {{
      if (!currentArticle) return;
      const frame = document.getElementById('phone-frame');
      frame.classList.toggle('desktop', currentViewport === 'desktop');
      frame.classList.toggle('editorial-pad', currentStyle === 'editorial');

      document.getElementById('style-orig-btn').classList.toggle('active', currentStyle === 'original');
      document.getElementById('style-ed-btn').classList.toggle('active', currentStyle === 'editorial');
      document.getElementById('vp-mobile-btn').classList.toggle('active', currentViewport === 'mobile');
      document.getElementById('vp-desktop-btn').classList.toggle('active', currentViewport === 'desktop');

      const saved = getSavedEdit(currentArticle, currentStyle);
      const baseHtml = currentBaseHtml(currentArticle, currentStyle);
      const rev = currentRev(currentArticle, currentStyle);

      document.getElementById('detail-title').textContent = currentArticle.title;
      document.getElementById('detail-sub').textContent =
        `海荔留学 · ${{currentStyle === 'original' ? '1:1 原版复刻（29篇实测参数）' : '海荔期刊体（升级版）'}}${{saved ? ' · 已加载你的本地修改' : ''}} · 复制时不含本标题栏`;
      document.getElementById('detail-content').innerHTML = saved ? saved.html : baseHtml;
      document.getElementById('detail-reset-btn').style.display = saved ? 'inline-block' : 'none';
      const banner = document.getElementById('sync-banner');
      banner.style.display = (saved && saved.baseRev && saved.baseRev !== rev) ? 'flex' : 'none';

      document.getElementById('info-date').textContent = currentArticle.date;
      document.getElementById('info-cat').textContent = currentArticle.category;
      document.getElementById('info-words').textContent = currentArticle.wordCount + ' 字';
      document.getElementById('info-imgs').textContent = currentArticle.bodyImages + ' 张（已托管）';
      const st = getStatus(currentArticle);
      document.getElementById('info-status').textContent = st === 'done' ? '已发布' : '待发布';
      document.getElementById('side-toggle-status').textContent = st === 'done' ? '改回待发布' : '标记为已发布';
      refreshLiveWordCount();
    }}

    function setStyleMode(mode) {{
      if (currentArticle && document.getElementById('detail-content').getAttribute('contenteditable') === 'true') {{
        persistCurrentEdit();
      }}
      currentStyle = mode;
      document.getElementById('detail-content').setAttribute('contenteditable', 'false');
      document.getElementById('detail-edit-btn').textContent = '开启直接编辑';
      document.getElementById('detail-edit-btn').classList.remove('editing-on');
      document.getElementById('fmt-bar').classList.remove('open');
      renderDetail();
    }}

    function setViewport(vp) {{
      currentViewport = vp;
      document.getElementById('phone-frame').classList.toggle('desktop', vp === 'desktop');
      document.getElementById('vp-mobile-btn').classList.toggle('active', vp === 'mobile');
      document.getElementById('vp-desktop-btn').classList.toggle('active', vp === 'desktop');
    }}

    function toggleEdit() {{
      const el = document.getElementById('detail-content');
      const btn = document.getElementById('detail-edit-btn');
      const fmtBar = document.getElementById('fmt-bar');
      const editing = el.getAttribute('contenteditable') === 'true';
      if (editing && currentArticle) {{
        persistCurrentEdit();
      }}
      el.setAttribute('contenteditable', editing ? 'false' : 'true');
      btn.textContent = editing ? '开启直接编辑' : '完成编辑（自动保存）';
      btn.classList.toggle('editing-on', !editing);
      fmtBar.classList.toggle('open', !editing);
      if (!editing) {{
        resetFmtHistory();
        syncFmtBarTop();
        try {{ document.execCommand('styleWithCSS', false, true); }} catch (e) {{}}
        syncFmtInspector();
      }}
      showToast(editing ? '已退出编辑，修改已保存到本机' : '已开启编辑：选中文字即可改字体/字号/颜色/下划线');
    }}

    function persistCurrentEdit() {{
      if (!currentArticle) return;
      const el = document.getElementById('detail-content');
      const map = loadEdits();
      map[editKey(currentArticle.id, currentStyle)] = {{
        html: el.innerHTML,
        baseRev: currentRev(currentArticle, currentStyle),
        updatedAt: new Date().toISOString(),
      }};
      saveEdits(map);
      document.getElementById('detail-reset-btn').style.display = 'inline-block';
    }}

    function resetCurrentEdit() {{
      if (!currentArticle) return;
      clearTimeout(saveTimer);
      saveTimer = null;
      const el = document.getElementById('detail-content');
      el.setAttribute('contenteditable', 'false');
      document.getElementById('detail-edit-btn').textContent = '开启直接编辑';
      document.getElementById('detail-edit-btn').classList.remove('editing-on');
      document.getElementById('fmt-bar').classList.remove('open');
      const map = loadEdits();
      delete map[editKey(currentArticle.id, currentStyle)];
      saveEdits(map);
      renderDetail();
      renderGrid();
      showToast('已还原为 AI 最新底稿');
    }}

    function toggleCurrentStatus() {{
      if (!currentArticle) return;
      const next = getStatus(currentArticle) === 'done' ? 'todo' : 'done';
      setStatus(currentArticle.id, next);
      renderDetail();
      showToast(next === 'done' ? '已标记为已发布' : '已改回待发布');
    }}

    function copyDetailRich() {{
      if (currentArticle && document.getElementById('detail-content').getAttribute('contenteditable') === 'true') {{
        persistCurrentEdit();
      }}
      const el = document.getElementById('detail-content');
      copyHtmlPayload(el.innerHTML, el.innerText);
    }}

    function copyDetailSource() {{
      if (currentArticle && document.getElementById('detail-content').getAttribute('contenteditable') === 'true') {{
        persistCurrentEdit();
      }}
      const el = document.getElementById('detail-content');
      copyPlainText(el.innerHTML.trim(), 'HTML 源码已复制');
    }}

    function copyDetailTitle() {{
      if (!currentArticle) return;
      copyPlainText(currentArticle.title, '标题已复制');
    }}

    function copyCoverUrl() {{
      if (!currentArticle) return;
      copyPlainText(currentArticle.cover, '封面图永久链接已复制');
    }}

    function downloadStandalone() {{
      if (!currentArticle) return;
      if (document.getElementById('detail-content').getAttribute('contenteditable') === 'true') {{
        persistCurrentEdit();
      }}
      const bodyHtml = document.getElementById('detail-content').innerHTML;
      const modeLabel = currentStyle === 'original' ? '1:1 原版复刻' : '海荔期刊体';
      const frameW = currentViewport === 'desktop' ? '718px' : '390px';
      const pad = currentStyle === 'editorial' ? '24px 0px 36px' : '24px 16px 36px';
      const hdrPad = currentStyle === 'editorial' ? '0 22px 14px' : '0 2px 12px';
      const safeTitle = escapeHtml(currentArticle.title).replace(/<\//g, '<\\/');
      const liveStats = computeTextWordStats(document.getElementById('detail-content').innerText || '');
      const fileContent = `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><meta name="referrer" content="no-referrer"><title>${{safeTitle}}</title></head><body style="margin:0;padding:0 16px 48px;background:#ECEAE4;font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;"><div style="position:sticky;top:0;z-index:999;margin:0 -16px 20px;display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;align-items:center;padding:10px 16px;background:#1E2E4F;color:#fff;font-size:13px;"><div style="display:flex;align-items:center;gap:10px;"><span>海荔留学 · ${{modeLabel}}</span><span style="padding:2px 9px;border-radius:4px;background:rgba(255,255,255,0.14);border:1px solid rgba(201,167,112,0.65);color:#FDF0D8;font-weight:700;font-size:12px;">正文 ${{liveStats.total}} 字 · 约 ${{liveStats.mins}} 分钟</span></div><button onclick="copyArt()" style="background:#C9A770;color:#1E2E4F;border:0;border-radius:5px;padding:6px 14px;font-weight:700;cursor:pointer;">一键复制富文本（粘进公众号）</button></div><div style="max-width:${{frameW}};margin:0 auto;background:#fff;padding:${{pad}};border-radius:6px;box-shadow:0 6px 24px rgba(0,0,0,0.08);"><div style="padding:${{hdrPad}};border-bottom:1px solid #f0ece5;margin-bottom:10px;"><h1 style="font-size:20px;margin:0 0 8px;color:#191919;">${{safeTitle}}</h1><div style="padding:5px 9px;margin:0 0 6px;background:#F6F4EF;border:1px solid #E5DFD3;border-radius:4px;font-size:12px;color:#1E2E4F;"><strong>正文字数：${{liveStats.total}} 字</strong>（中文 ${{liveStats.cjk}} 字 · 含标点 ${{liveStats.chars}} 字符） · 结构：${{escapeHtml(currentArticle.category)}}</div><p style="font-size:12px;color:#8a8a8a;margin:0;">复制时不含本标题栏与字数统计条</p></div><div id="art">${{bodyHtml}}</div></div><script>async function copyArt(){{const n=document.getElementById('art');try{{await navigator.clipboard.write([new ClipboardItem({{'text/html':new Blob([n.innerHTML],{{type:'text/html'}}),'text/plain':new Blob([n.innerText],{{type:'text/plain'}})}})]);alert('富文本已复制，可直接 Ctrl+V / Cmd+V 粘进公众号后台');}}catch(e){{const r=document.createRange();r.selectNodeContents(n);const s=window.getSelection();s.removeAllRanges();s.addRange(r);document.execCommand('copy');s.removeAllRanges();alert('已复制富文本');}}}}<\\/script></body></html>`;
      const blob = new Blob([fileContent], {{ type: 'text/html;charset=utf-8' }});
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `海荔留学_${{currentArticle.dateCompact}}_${{currentArticle.shortName}}_公众号排版预览.html`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(a.href);
      showToast('已下载单篇独立 .html');
    }}

    function openSpec() {{
      document.getElementById('spec-params-table').innerHTML = STUDIO.specRows.map(r =>
        `<tr><th>${{escapeHtml(r[0])}}</th><td>${{escapeHtml(r[1])}}</td></tr>`
      ).join('');
      document.getElementById('spec-assets-table').innerHTML = STUDIO.assets.map((a, idx) =>
        `<tr><th>${{escapeHtml(a[0])}}</th><td><span class="asset-url">${{escapeHtml(a[1])}}</span> <button class="mini-btn" style="margin-left:6px;" onclick="copyAssetUrl(${{idx}})">复制</button></td></tr>`
      ).join('');
      document.getElementById('spec-modal').classList.add('open');
    }}

    function copyAssetUrl(idx) {{
      const asset = STUDIO.assets[idx];
      if (!asset) return;
      copyPlainText(asset[1], '链接已复制');
    }}

    function closeSpec() {{
      document.getElementById('spec-modal').classList.remove('open');
    }}

    document.getElementById('card-grid').addEventListener('click', e => {{
      const btn = e.target.closest('button[data-action]');
      if (btn) {{
        e.stopPropagation();
        const id = btn.dataset.id;
        if (btn.dataset.action === 'toggle-status') quickToggleStatus(id);
        else if (btn.dataset.action === 'copy-rich') quickCopyRich(id);
        return;
      }}
      const card = e.target.closest('article.card[data-id]');
      if (card) openDetail(card.dataset.id);
    }});
    document.getElementById('search-input').addEventListener('input', e => {{
      searchQuery = e.target.value;
      renderGrid();
    }});

    function compressImageFile(file) {{
      return new Promise((resolve, reject) => {{
        const reader = new FileReader();
        reader.onerror = () => reject(new Error('读取图片失败'));
        reader.onload = () => {{
          const img = new Image();
          img.onerror = () => reject(new Error('无法解析该图片格式'));
          img.onload = () => {{
            const maxW = 1080;
            const scale = img.naturalWidth > maxW ? (maxW / img.naturalWidth) : 1;
            const w = Math.max(1, Math.round(img.naturalWidth * scale));
            const h = Math.max(1, Math.round(img.naturalHeight * scale));
            const canvas = document.createElement('canvas');
            canvas.width = w;
            canvas.height = h;
            const ctx = canvas.getContext('2d');
            const keepPng = file.type === 'image/png' && file.size <= 450 * 1024;
            if (!keepPng) {{
              ctx.fillStyle = '#FFFFFF';
              ctx.fillRect(0, 0, w, h);
            }}
            ctx.drawImage(img, 0, 0, w, h);
            const mime = keepPng ? 'image/png' : 'image/jpeg';
            const dataUrl = keepPng ? canvas.toDataURL('image/png') : canvas.toDataURL('image/jpeg', 0.82);
            const approxKb = Math.round((dataUrl.length * 3) / 4 / 1024);
            resolve({{ dataUrl, width: w, height: h, ratio: (h / w).toFixed(7), kb: approxKb, mime }});
          }};
          img.src = reader.result;
        }};
        reader.readAsDataURL(file);
      }});
    }}

    function buildInsertedImageBlock(info) {{
      const wrap = document.createElement('section');
      if (currentStyle === 'editorial') {{
        wrap.setAttribute('style', 'padding: 6px 22px 20px; box-sizing: border-box;');
        wrap.innerHTML = `<section style="text-align: center; line-height: 0; box-sizing: border-box;"><img src="${{info.dataUrl}}" style="vertical-align: middle; max-width: 100%; width: 100%; border-radius: 4px; box-sizing: border-box;" data-ratio="${{info.ratio}}" data-w="${{info.width}}" _width="100%"></section><p style="margin: 8px 0px 0px; padding: 0px; text-align: center; font-size: 12px; color: #8A8A8A; letter-spacing: 0.04em; line-height: 1.5; box-sizing: border-box;">— 图片来源：海荔配图（可点击修改）</p>`;
      }} else {{
        wrap.setAttribute('style', 'box-sizing: border-box;');
        wrap.innerHTML = `<section style="text-align: center; margin-top: 12px; margin-bottom: 4px; line-height: 0; box-sizing: border-box;"><section style="max-width: 100%; vertical-align: middle; display: inline-block; line-height: 0; width: 100%; box-sizing: border-box;"><img src="${{info.dataUrl}}" style="vertical-align: middle; max-width: 100%; width: 100%; box-sizing: border-box;" data-ratio="${{info.ratio}}" data-w="${{info.width}}" _width="100%"></section></section><section style="text-align: left; font-size: 12px; color: rgb(138, 138, 138); margin-bottom: 12px; box-sizing: border-box;"><p style="margin: 0px; padding: 0px; box-sizing: border-box;">■（图片来源：海荔配图）</p></section><p style="white-space: normal; margin: 0px; padding: 0px; box-sizing: border-box;">&nbsp;</p>`;
      }}
      return wrap;
    }}

    async function handleImageFiles(files, targetEl) {{
      if (!currentArticle) return;
      const imgFiles = Array.from(files || []).filter(f => f && f.type && f.type.startsWith('image/'));
      if (!imgFiles.length) {{
        showToast('请拖入图片文件（JPG / PNG / WebP）');
        return;
      }}
      const root = document.getElementById('detail-content');
      const rootSec = root.firstElementChild || root;
      const replaceTarget = (targetEl && targetEl.tagName === 'IMG' && root.contains(targetEl)) ? targetEl : null;

      let anchor = null;
      if (!replaceTarget && targetEl && root.contains(targetEl)) {{
        let node = targetEl;
        while (node && node.parentElement && node.parentElement !== rootSec && node.parentElement !== root) {{
          node = node.parentElement;
        }}
        if (node && (node.parentElement === rootSec || node.parentElement === root)) anchor = node;
      }}

      for (let i = 0; i < imgFiles.length; i++) {{
        try {{
          const info = await compressImageFile(imgFiles[i]);
          if (i === 0 && replaceTarget) {{
            replaceTarget.src = info.dataUrl;
            replaceTarget.setAttribute('data-w', String(info.width));
            replaceTarget.setAttribute('data-ratio', String(info.ratio));
            showToast(`已替换配图（约 ${{info.kb}} KB，已尝试保存本地）`);
          }} else {{
            const block = buildInsertedImageBlock(info);
            if (anchor && anchor.parentElement) {{
              anchor.insertAdjacentElement('afterend', block);
              anchor = block;
            }} else {{
              rootSec.appendChild(block);
              anchor = block;
            }}
            showToast(`已插入配图（约 ${{info.kb}} KB，可点编辑改图注）`);
          }}
          persistCurrentEdit();
        }} catch (err) {{
          showToast('图片处理失败：' + (err.message || err));
        }}
      }}
      const sub = document.getElementById('detail-sub');
      if (sub && !sub.textContent.includes('已加载你的本地修改')) {{
        sub.textContent = sub.textContent.replace(' · 复制时不含本标题栏', ' · 已加载你的本地修改 · 复制时不含本标题栏');
      }}
    }}

    const detailOverlay = document.getElementById('detail-overlay');
    const detailContentEl = document.getElementById('detail-content');
    const dropBanner = document.getElementById('drop-banner');
    detailOverlay.addEventListener('dragover', e => {{
      if (e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files')) {{
        e.preventDefault();
        detailContentEl.classList.add('drop-active');
        dropBanner.classList.add('show');
      }}
    }});
    detailOverlay.addEventListener('dragleave', e => {{
      if (e.target === detailOverlay || !detailOverlay.contains(e.relatedTarget)) {{
        detailContentEl.classList.remove('drop-active');
        dropBanner.classList.remove('show');
      }}
    }});
    detailOverlay.addEventListener('drop', e => {{
      if (!e.dataTransfer || !e.dataTransfer.files || !e.dataTransfer.files.length) return;
      e.preventDefault();
      detailContentEl.classList.remove('drop-active');
      dropBanner.classList.remove('show');
      handleImageFiles(e.dataTransfer.files, e.target);
    }});
    document.getElementById('img-file-input').addEventListener('change', e => {{
      if (e.target.files && e.target.files.length) {{
        handleImageFiles(e.target.files, null);
        e.target.value = '';
      }}
    }});
    document.getElementById('detail-content').addEventListener('input', () => {{
      if (!currentArticle || document.getElementById('detail-content').getAttribute('contenteditable') !== 'true') return;
      clearTimeout(saveTimer);
      saveTimer = setTimeout(() => {{
        persistCurrentEdit();
        const sub = document.getElementById('detail-sub');
        if (!sub.textContent.includes('已自动保存')) {{
          sub.textContent = sub.textContent.replace(' · 复制时不含本标题栏', ' · 已自动保存本地修改 · 复制时不含本标题栏');
        }}
      }}, 350);
    }});
    document.addEventListener('keydown', e => {{
      if (e.key === 'Escape') {{
        if (document.getElementById('spec-modal').classList.contains('open')) closeSpec();
        else if (document.getElementById('detail-overlay').classList.contains('open')) closeDetail();
      }}
    }});

    // ===== Rich-text Inline Formatting & Real-time Selection Inspector =====
    let lastRange = null;
    let fmtHistory = [];
    let fmtHistIdx = -1;
    let fmtHistTimer = null;

    function resetFmtHistory() {{
      const root = document.getElementById('detail-content');
      if (!root) return;
      fmtHistory = [root.innerHTML];
      fmtHistIdx = 0;
    }}

    function pushFmtHistory() {{
      const root = document.getElementById('detail-content');
      if (!root) return;
      const snap = root.innerHTML;
      if (fmtHistIdx >= 0 && fmtHistory[fmtHistIdx] === snap) return;
      fmtHistory = fmtHistory.slice(0, fmtHistIdx + 1);
      fmtHistory.push(snap);
      if (fmtHistory.length > 40) fmtHistory.shift();
      fmtHistIdx = fmtHistory.length - 1;
    }}

    function isOpaqueBg(bg) {{
      if (!bg || bg === 'transparent') return false;
      const m = bg.match(/rgba?\(\s*\d+\s*,\s*\d+\s*,\s*\d+(?:\s*,\s*([0-9.]+))?\s*\)/i);
      if (!m) return true;
      return m[1] === undefined || parseFloat(m[1]) > 0.01;
    }}

    function syncFmtBarTop() {{
      const bar = document.querySelector('.detail-bar');
      const fmt = document.getElementById('fmt-bar');
      if (bar && fmt && window.innerWidth > 600) {{
        fmt.style.top = bar.offsetHeight + 'px';
      }} else if (fmt) {{
        fmt.style.top = '';
      }}
    }}
    window.addEventListener('resize', syncFmtBarTop);

    function rgbToHex(rgb) {{
      if (!rgb) return '#3e3e3e';
      if (rgb.startsWith('#')) return rgb.toLowerCase();
      const m = rgb.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/i);
      if (!m) return '#3e3e3e';
      return '#' + [m[1], m[2], m[3]].map(n => Number(n).toString(16).padStart(2, '0')).join('');
    }}

    function friendlyFontName(ff) {{
      if (!ff) return '默认无衬线';
      const first = ff.split(',')[0].replace(/['"]/g, '').trim().toLowerCase();
      if (first.includes('songti') || first.includes('simsun') || first.includes('stsong')) return '宋体';
      if (first.includes('kaiti') || first.includes('stkaiti')) return '楷体';
      if (first.includes('heiti') || first.includes('simhei')) return '黑体';
      if (first.includes('microsoft yahei')) return '微软雅黑';
      if (first.includes('pingfang')) return '苹方';
      if (first.includes('georgia') || first.includes('times new roman')) return 'Georgia 衬线';
      return '默认无衬线';
    }}

    function saveSelectionIfInside() {{
      const root = document.getElementById('detail-content');
      const sel = window.getSelection();
      if (!sel || !sel.rangeCount || !root) return;
      const r = sel.getRangeAt(0);
      if (root.contains(r.commonAncestorContainer)) {{
        lastRange = r.cloneRange();
      }}
    }}

    function restoreSelection() {{
      const root = document.getElementById('detail-content');
      if (!lastRange || !root || !root.contains(lastRange.commonAncestorContainer)) return null;
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(lastRange);
      return lastRange;
    }}

    function getActiveElement() {{
      const root = document.getElementById('detail-content');
      const sel = window.getSelection();
      let node = (sel && sel.rangeCount) ? sel.getRangeAt(0).startContainer : (lastRange ? lastRange.startContainer : null);
      if (!node || !root || !root.contains(node)) return null;
      return node.nodeType === 1 ? node : node.parentElement;
    }}

    function findClosestBlock(el) {{
      const root = document.getElementById('detail-content');
      let cur = el;
      let leafSection = null;
      while (cur && cur !== root) {{
        const tag = cur.tagName;
        if (['P', 'LI', 'TD', 'TH', 'DIV', 'H1', 'H2', 'H3'].includes(tag)) return cur;
        if (!leafSection && tag === 'SECTION' && !cur.querySelector('p, section, table')) leafSection = cur;
        cur = cur.parentElement;
      }}
      return leafSection || el;
    }}

    function syncFmtInspector() {{
      const fmtBar = document.getElementById('fmt-bar');
      if (!fmtBar || !fmtBar.classList.contains('open')) return;
      saveSelectionIfInside();
      const el = getActiveElement();
      if (!el) return;
      const cs = window.getComputedStyle(el);
      const block = findClosestBlock(el) || el;
      const bcs = window.getComputedStyle(block);

      const fontLabel = friendlyFontName(cs.fontFamily);
      const fontSize = Math.round(parseFloat(cs.fontSize) || 16) + 'px';
      const weight = parseInt(cs.fontWeight, 10) || 400;
      const isBold = weight >= 600;
      const isItalic = cs.fontStyle === 'italic';
      let hasUnderline = false;
      let hasStrike = false;
      let decoStyle = '';
      let walk = el;
      const root = document.getElementById('detail-content');
      while (walk && walk !== root) {{
        const wcs = window.getComputedStyle(walk);
        const wdeco = (wcs.textDecorationLine || wcs.textDecoration || '').toLowerCase();
        if (wdeco.includes('underline') && !hasUnderline) {{
          hasUnderline = true;
          decoStyle = (wcs.textDecorationStyle || '').toLowerCase();
        }}
        if (wdeco.includes('line-through')) hasStrike = true;
        if (walk === block) break;
        walk = walk.parentElement;
      }}
      const ulLabel = hasUnderline ? (decoStyle === 'dashed' ? '虚下划线' : (decoStyle === 'wavy' ? '波浪线' : '下划线')) : '';
      const hex = rgbToHex(cs.color);
      let bgHex = '';
      let bgWalk = el;
      while (bgWalk && bgWalk !== root) {{
        const bbg = window.getComputedStyle(bgWalk).backgroundColor;
        if (isOpaqueBg(bbg)) {{
          bgHex = rgbToHex(bbg);
          break;
        }}
        if (bgWalk === block) break;
        bgWalk = bgWalk.parentElement;
      }}
      const lsRaw = bcs.letterSpacing === 'normal' ? 0 : parseFloat(bcs.letterSpacing) || 0;
      const lsStr = (Math.round(lsRaw * 10) / 10) + 'px';
      const lhPx = parseFloat(bcs.lineHeight);
      const fsPx = parseFloat(bcs.fontSize) || 16;
      const lhRatio = isNaN(lhPx) ? 'normal' : (Math.round((lhPx / fsPx) * 10) / 10).toString();
      const align = (bcs.textAlign || 'justify').toLowerCase();
      const alignMap = {{ left: '左对齐', center: '居中', right: '右对齐', justify: '两端对齐', start: '左对齐' }};

      // Update active buttons
      document.getElementById('btn-bold').classList.toggle('active', isBold);
      document.getElementById('btn-italic').classList.toggle('active', isItalic);
      document.getElementById('btn-underline').classList.toggle('active', hasUnderline);
      document.getElementById('btn-strike').classList.toggle('active', hasStrike);
      ['left','center','right','justify'].forEach(a => {{
        const btn = document.getElementById('btn-align-' + a);
        if (btn) btn.classList.toggle('active', align === a || (a === 'left' && align === 'start'));
      }});

      // Sync dropdowns/color input
      const fontSel = document.getElementById('fmt-font');
      if (fontSel) {{
        const fontValMap = {{
          '苹方': "'PingFang SC', 'Hiragino Sans GB', sans-serif",
          '微软雅黑': "'Microsoft YaHei', sans-serif",
          '宋体': "'Songti SC', Georgia, serif",
          '楷体': "'Kaiti SC', STKaiti, KaiTi, serif",
          '黑体': "'Heiti SC', SimHei, sans-serif",
          'Georgia 衬线': "Georgia, 'Times New Roman', serif",
        }};
        fontSel.value = fontValMap[fontLabel] || '';
      }}
      const colorInp = document.getElementById('fmt-color');
      if (colorInp && /^#[0-9a-f]{{6}}$/i.test(hex)) colorInp.value = hex;
      const sizeSel = document.getElementById('fmt-size');
      if (sizeSel) {{
        const opt = Array.from(sizeSel.options).find(o => o.value === fontSize);
        if (opt) sizeSel.value = fontSize;
      }}
      const lsSel = document.getElementById('fmt-ls');
      if (lsSel) {{
        const opt = Array.from(lsSel.options).find(o => o.value === lsStr);
        lsSel.value = opt ? lsStr : '';
      }}
      const lhSel = document.getElementById('fmt-lh');
      if (lhSel) {{
        const normLh = lhRatio.endsWith('.0') ? lhRatio.slice(0, -2) : lhRatio;
        const opt = Array.from(lhSel.options).find(o => o.value === lhRatio || o.value === normLh);
        lhSel.value = opt ? opt.value : '';
      }}

      const chips = [];
      const selObj = window.getSelection();
      if (selObj && selObj.rangeCount && !selObj.getRangeAt(0).collapsed && root.contains(selObj.getRangeAt(0).commonAncestorContainer)) {{
        const selStats = computeTextWordStats(selObj.toString());
        if (selStats.total > 0) {{
          chips.push(`<span class="fmt-chip" style="background:#FDF0D8;border-color:#C9A770;font-weight:700;">已选中 ${{selStats.total}} 字</span>`);
        }}
      }}
      chips.push(
        `<span class="fmt-chip">${{escapeHtml(fontLabel)}}</span>`,
        `<span class="fmt-chip">字号 ${{escapeHtml(fontSize)}}</span>`,
        `<span class="fmt-chip">${{isBold ? '加粗' : '常规'}}${{isItalic ? '·斜体' : ''}}${{ulLabel ? '·' + ulLabel : ''}}${{hasStrike ? '·删除线' : ''}}</span>`,
        `<span class="fmt-chip"><span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${{hex}};border:1px solid rgba(0,0,0,.2);vertical-align:middle;margin-right:4px;"></span>${{hex.toUpperCase()}}</span>`,
      );
      if (bgHex && bgHex !== '#ffffff') chips.push(`<span class="fmt-chip">底 ${{bgHex.toUpperCase()}}</span>`);
      chips.push(`<span class="fmt-chip">字距 ${{escapeHtml(lsStr)}}</span>`);
      chips.push(`<span class="fmt-chip">行距 ${{escapeHtml(lhRatio)}}</span>`);
      chips.push(`<span class="fmt-chip">${{alignMap[align] || align}}</span>`);
      document.getElementById('fmt-readout').innerHTML = '<strong>当前格式：</strong>' + chips.join('');
    }}

    function ensureEditActive() {{
      const root = document.getElementById('detail-content');
      if (root.getAttribute('contenteditable') !== 'true') {{
        toggleEdit();
      }}
      try {{ document.execCommand('styleWithCSS', false, true); }} catch (e) {{}}
    }}

    function stripStyleKeysFromTree(container, keys) {{
      if (!container || !keys.length) return;
      container.querySelectorAll('*').forEach(node => {{
        if (!node.style) return;
        keys.forEach(k => {{ node.style[k] = ''; }});
      }});
    }}

    function findExactWrapperSpan(range) {{
      if (!range || range.collapsed) return null;
      const sc = range.startContainer;
      const ec = range.endContainer;
      const root = document.getElementById('detail-content');
      if (sc === ec && sc.nodeType === 1 && sc.tagName === 'SPAN' && sc !== root) {{
        if (range.startOffset === 0 && range.endOffset === sc.childNodes.length) {{
          return sc;
        }}
      }}
      if (sc === ec && sc.nodeType === 3 && sc.parentElement && sc.parentElement.tagName === 'SPAN' && sc.parentElement !== root) {{
        const sp = sc.parentElement;
        if (sp.childNodes.length === 1 && range.startOffset === 0 && range.endOffset === sc.nodeValue.length) {{
          return sp;
        }}
      }}
      if (sc.nodeType === 1 && ec.nodeType === 1 && sc === ec && range.endOffset - range.startOffset === 1) {{
        const child = sc.childNodes[range.startOffset];
        if (child && child.nodeType === 1 && child.tagName === 'SPAN') return child;
      }}
      return null;
    }}

    function applySpanStyle(styleMap, opts = {{}}) {{
      ensureEditActive();
      const range = restoreSelection();
      if (!range || range.collapsed) {{
        showToast('请先用鼠标选中要修改的文字');
        return;
      }}
      if (!opts.skipHistory) pushFmtHistory();
      const keys = Object.keys(styleMap);
      const existing = findExactWrapperSpan(range);
      if (existing) {{
        stripStyleKeysFromTree(existing, keys);
        keys.forEach(k => {{ existing.style[k] = styleMap[k]; }});
        existing.style.boxSizing = 'border-box';
        const nr = document.createRange();
        nr.selectNodeContents(existing);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(nr);
        lastRange = nr.cloneRange();
        if (!opts.skipHistory) pushFmtHistory();
        persistCurrentEdit();
        syncFmtInspector();
        return;
      }}
      const span = document.createElement('span');
      keys.forEach(k => {{ span.style[k] = styleMap[k]; }});
      span.style.boxSizing = 'border-box';
      try {{
        const frag = range.extractContents();
        stripStyleKeysFromTree(frag, keys);
        span.appendChild(frag);
        range.insertNode(span);
        const newRange = document.createRange();
        newRange.selectNodeContents(span);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(newRange);
        lastRange = newRange.cloneRange();
      }} catch (err) {{
        showToast('无法跨越该容器修改，请缩小选中范围');
        return;
      }}
      if (!opts.skipHistory) pushFmtHistory();
      persistCurrentEdit();
      syncFmtInspector();
    }}

    function clearStyleProp(keys) {{
      ensureEditActive();
      const range = restoreSelection();
      if (!range || range.collapsed) {{
        showToast('请先用鼠标选中要修改的文字');
        return;
      }}
      pushFmtHistory();
      const existing = findExactWrapperSpan(range);
      if (existing) {{
        keys.forEach(k => {{ existing.style[k] = ''; }});
        stripStyleKeysFromTree(existing, keys);
        const nr = document.createRange();
        nr.selectNodeContents(existing);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(nr);
        lastRange = nr.cloneRange();
        pushFmtHistory();
        persistCurrentEdit();
        syncFmtInspector();
        return;
      }}
      const map = {{}};
      keys.forEach(k => {{ map[k] = 'inherit'; }});
      applySpanStyle(map, {{ skipHistory: true }});
      pushFmtHistory();
    }}

    function execFmt(cmd) {{
      ensureEditActive();
      const root = document.getElementById('detail-content');
      if (cmd === 'undo') {{
        if (fmtHistIdx > 0) {{
          fmtHistIdx -= 1;
          root.innerHTML = fmtHistory[fmtHistIdx];
          lastRange = null;
          persistCurrentEdit();
          showToast('已撤销上一步');
        }} else {{
          try {{ document.execCommand('undo', false, null); persistCurrentEdit(); }} catch (e) {{}}
        }}
        refreshLiveWordCount();
        return;
      }}
      if (cmd === 'redo') {{
        if (fmtHistIdx < fmtHistory.length - 1) {{
          fmtHistIdx += 1;
          root.innerHTML = fmtHistory[fmtHistIdx];
          lastRange = null;
          persistCurrentEdit();
          showToast('已重做');
        }} else {{
          try {{ document.execCommand('redo', false, null); persistCurrentEdit(); }} catch (e) {{}}
        }}
        refreshLiveWordCount();
        return;
      }}
      const r = restoreSelection();
      if (!r || r.collapsed) {{
        showToast('请先用鼠标选中要修改的文字');
        return;
      }}
      pushFmtHistory();
      try {{ document.execCommand('styleWithCSS', false, true); }} catch (e) {{}}
      document.execCommand(cmd, false, null);
      pushFmtHistory();
      persistCurrentEdit();
      syncFmtInspector();
    }}

    function applyFont(val) {{
      if (!val) {{
        clearStyleProp(['fontFamily']);
        showToast('已恢复默认无衬线字体');
      }} else {{
        applySpanStyle({{ fontFamily: val }});
        showToast('已应用所选字体');
      }}
    }}

    function applySize(val) {{
      if (!val) return;
      applySpanStyle({{ fontSize: val }});
      showToast('已设为 ' + val);
    }}

    function applyColor(hex, isLive = false) {{
      if (!hex) return;
      applySpanStyle({{ color: hex }}, {{ skipHistory: isLive }});
    }}

    function applyBg(val) {{
      if (val === 'transparent') {{
        clearStyleProp(['backgroundColor', 'padding', 'borderRadius']);
        showToast('已清除文字底色');
      }} else {{
        applySpanStyle({{ backgroundColor: val, padding: '1px 3px', borderRadius: '2px' }});
      }}
    }}

    function applyPreset(kind) {{
      if (kind === 'dashed') {{
        applySpanStyle({{
          color: 'rgb(50, 67, 111)',
          fontWeight: '700',
          textDecorationLine: 'underline',
          textDecorationStyle: 'dashed',
          textDecorationColor: 'rgb(255, 202, 0)',
          textDecorationThickness: '2px',
        }});
        showToast('已套用：海荔深蓝加粗 + 黄虚线');
      }} else if (kind === 'wavy') {{
        applySpanStyle({{
          color: 'rgb(50, 67, 111)',
          fontWeight: '700',
          textDecorationLine: 'underline',
          textDecorationStyle: 'wavy',
          textDecorationColor: 'rgb(255, 202, 0)',
          textDecorationThickness: '2px',
        }});
        showToast('已套用：海荔深蓝加粗 + 黄波浪');
      }} else if (kind === 'goldbg') {{
        applySpanStyle({{
          backgroundColor: '#FDF0D8',
          color: '#2C2C2C',
          fontWeight: '600',
          padding: '1px 4px',
          borderRadius: '2px',
        }});
        showToast('已套用：期刊淡金底高亮');
      }}
    }}

    function applyBlockProp(prop, val) {{
      if (!val) return;
      ensureEditActive();
      restoreSelection();
      const el = getActiveElement();
      if (!el) {{
        showToast('请先点击要调整的段落');
        return;
      }}
      const block = findClosestBlock(el);
      if (block) {{
        pushFmtHistory();
        block.style[prop] = val;
        pushFmtHistory();
        persistCurrentEdit();
        syncFmtInspector();
        showToast('已更新当前段落样式');
      }}
    }}

    function clearInlineFormat() {{
      ensureEditActive();
      const range = restoreSelection();
      if (!range || range.collapsed) {{
        showToast('请先选中要清除格式的文字');
        return;
      }}
      const probe = range.cloneContents();
      if (probe.querySelector && probe.querySelector('img, p, section, table, ul, ol, li, div, br')) {{
        showToast('请只选中同一段内的纯文字再清除格式（避免误删图片或分段）');
        return;
      }}
      pushFmtHistory();
      const existing = findExactWrapperSpan(range);
      const plain = range.toString();
      const textNode = document.createTextNode(plain);
      if (existing) {{
        existing.replaceWith(textNode);
      }} else {{
        range.deleteContents();
        range.insertNode(textNode);
      }}
      const newRange = document.createRange();
      newRange.selectNodeContents(textNode);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(newRange);
      lastRange = newRange.cloneRange();
      pushFmtHistory();
      persistCurrentEdit();
      syncFmtInspector();
      showToast('已清除选中文字格式');
    }}

    document.addEventListener('selectionchange', () => {{
      if (document.getElementById('fmt-bar').classList.contains('open')) {{
        syncFmtInspector();
      }}
    }});
    document.getElementById('detail-content').addEventListener('mouseup', syncFmtInspector);
    document.getElementById('detail-content').addEventListener('keyup', syncFmtInspector);
    document.getElementById('detail-content').addEventListener('input', () => {{
      refreshLiveWordCount();
      if (fmtHistTimer) clearTimeout(fmtHistTimer);
      fmtHistTimer = setTimeout(pushFmtHistory, 350);
    }});
    document.getElementById('fmt-bar').addEventListener('mouseenter', syncFmtBarTop);

    renderKpis();
    renderPills();
    renderGrid();
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    build_studio()
