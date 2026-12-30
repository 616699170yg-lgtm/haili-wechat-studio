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


def count_cjk_words(original_html: str) -> tuple[int, int]:
    """Only generated, escaped markup here; edited HTML uses the shared DOM walker."""
    body = re.split(r'<[^>]*(?:data-hl-ending\b|' + article_builder.LEGACY_OFFER + r')', original_html, 1)[0]
    body = re.sub(r'<p\b[^>]*data-hl-cap\b[^>]*>.*?</p>', '', body, flags=re.S)
    body = re.sub(r'<section\b[^>]*data-hl-source-note\b[^>]*>.*?</section>', '', body, flags=re.S)
    body = re.sub(r'</?(?:' + '|'.join(article_builder.WORD_BLOCKS) + r')\b[^>]*>', '\n', body)
    text = html.unescape(re.sub(r'<[^>]*>', '', body)).replace('\u200b', '').replace('\ufeff', '')
    text = '\n'.join(line for line in text.splitlines() if line.strip() != article_builder.LEGACY_BRIDGE
                     and not re.match(r'^\s*(图源|图片来源)[:：]', line))
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    return cjk + len(re.findall(article_builder.WORD_TOKEN, text)), cjk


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
            article.get("opening_subtitle", ""),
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


QR_ENGINE_JS = r"""
    // Compact ISO/IEC 18004 QR Code Model 2 Encoder (Byte mode, ECC Level M, Versions 1-10)
    const QR_VER_M = [
      null,
      { total: 26, ecPerBlk: 10, g1Blks: 1, g1Data: 16, g2Blks: 0, g2Data: 0, align: [] },
      { total: 44, ecPerBlk: 16, g1Blks: 1, g1Data: 28, g2Blks: 0, g2Data: 0, align: [6, 18] },
      { total: 70, ecPerBlk: 26, g1Blks: 1, g1Data: 44, g2Blks: 0, g2Data: 0, align: [6, 22] },
      { total: 100, ecPerBlk: 18, g1Blks: 2, g1Data: 32, g2Blks: 0, g2Data: 0, align: [6, 26] },
      { total: 134, ecPerBlk: 24, g1Blks: 2, g1Data: 43, g2Blks: 0, g2Data: 0, align: [6, 30] },
      { total: 172, ecPerBlk: 16, g1Blks: 4, g1Data: 27, g2Blks: 0, g2Data: 0, align: [6, 34] },
      { total: 196, ecPerBlk: 18, g1Blks: 4, g1Data: 31, g2Blks: 0, g2Data: 0, align: [6, 22, 38] },
      { total: 242, ecPerBlk: 22, g1Blks: 2, g1Data: 38, g2Blks: 2, g2Data: 39, align: [6, 24, 42] },
      { total: 292, ecPerBlk: 22, g1Blks: 3, g1Data: 36, g2Blks: 2, g2Data: 37, align: [6, 26, 46] },
      { total: 346, ecPerBlk: 26, g1Blks: 4, g1Data: 43, g2Blks: 1, g2Data: 44, align: [6, 28, 50] },
    ];
    const QR_GF_EXP = new Uint8Array(512);
    const QR_GF_LOG = new Uint8Array(256);
    (() => {
      let x = 1;
      for (let i = 0; i < 255; i++) {
        QR_GF_EXP[i] = x; QR_GF_LOG[x] = i;
        x <<= 1; if (x & 0x100) x ^= 0x11d;
      }
      for (let i = 255; i < 512; i++) QR_GF_EXP[i] = QR_GF_EXP[i - 255];
    })();
    function qrGfMul(a, b) { return (a === 0 || b === 0) ? 0 : QR_GF_EXP[QR_GF_LOG[a] + QR_GF_LOG[b]]; }
    function qrRsEncode(data, ecLen) {
      let gen = [1];
      for (let i = 0; i < ecLen; i++) {
        const next = new Array(gen.length + 1).fill(0);
        for (let j = 0; j < gen.length; j++) {
          next[j] ^= gen[j];
          next[j + 1] ^= qrGfMul(gen[j], QR_GF_EXP[i]);
        }
        gen = next;
      }
      const rem = new Uint8Array(ecLen);
      for (const b of data) {
        const factor = b ^ rem[0];
        for (let i = 0; i < ecLen - 1; i++) rem[i] = rem[i + 1];
        rem[ecLen - 1] = 0;
        for (let i = 0; i < ecLen; i++) rem[i] ^= qrGfMul(gen[i + 1], factor);
      }
      return Array.from(rem);
    }
    function qrBchFormat(mask) {
      let rem = mask << 10;
      for (let i = 14; i >= 10; i--) if ((rem >> i) & 1) rem ^= 0x537 << (i - 10);
      return ((mask << 10) | rem) ^ 0x5412;
    }
    function qrBchVersion(ver) {
      let rem = ver << 12;
      for (let i = 17; i >= 12; i--) if ((rem >> i) & 1) rem ^= 0x1f25 << (i - 12);
      return (ver << 12) | rem;
    }
    function generateQrMatrix(text) {
      const bytes = Array.from(new TextEncoder().encode(text));
      let ver = 1;
      while (ver <= 10) {
        const sp = QR_VER_M[ver];
        const cap = sp.g1Blks * sp.g1Data + sp.g2Blks * sp.g2Data;
        if (4 + (ver <= 9 ? 8 : 16) + bytes.length * 8 <= cap * 8) break;
        ver++;
      }
      if (ver > 10) return null;
      const sp = QR_VER_M[ver];
      const cap = sp.g1Blks * sp.g1Data + sp.g2Blks * sp.g2Data;
      const bits = [];
      const pushBits = (v, l) => { for (let i = l - 1; i >= 0; i--) bits.push((v >> i) & 1); };
      pushBits(4, 4);
      pushBits(bytes.length, ver <= 9 ? 8 : 16);
      for (const b of bytes) pushBits(b, 8);
      const maxBits = cap * 8;
      for (let i = 0; i < 4 && bits.length < maxBits; i++) bits.push(0);
      while (bits.length % 8 !== 0) bits.push(0);
      const pads = [0xec, 0x11]; let pi = 0;
      while (bits.length < maxBits) pushBits(pads[pi++ % 2], 8);
      const cw = [];
      for (let i = 0; i < bits.length; i += 8) {
        let v = 0; for (let j = 0; j < 8; j++) v = (v << 1) | bits[i + j];
        cw.push(v);
      }
      const dBlks = [], eBlks = []; let off = 0;
      for (let b = 0; b < sp.g1Blks; b++) { const blk = cw.slice(off, off + sp.g1Data); off += sp.g1Data; dBlks.push(blk); eBlks.push(qrRsEncode(blk, sp.ecPerBlk)); }
      for (let b = 0; b < sp.g2Blks; b++) { const blk = cw.slice(off, off + sp.g2Data); off += sp.g2Data; dBlks.push(blk); eBlks.push(qrRsEncode(blk, sp.ecPerBlk)); }
      const inter = [];
      const maxD = Math.max(sp.g1Data, sp.g2Data);
      for (let i = 0; i < maxD; i++) for (const blk of dBlks) if (i < blk.length) inter.push(blk[i]);
      for (let i = 0; i < sp.ecPerBlk; i++) for (const blk of eBlks) inter.push(blk[i]);
      const size = ver * 4 + 17;
      const mat = Array.from({ length: size }, () => new Int8Array(size).fill(-1));
      const isF = Array.from({ length: size }, () => new Uint8Array(size));
      const setF = (r, c, v) => { if (r >= 0 && r < size && c >= 0 && c < size) { mat[r][c] = v ? 1 : 0; isF[r][c] = 1; } };
      const drawFinder = (r0, c0) => {
        for (let dr = -1; dr <= 7; dr++) for (let dc = -1; dc <= 7; dc++) {
          const r = r0 + dr, c = c0 + dc;
          if (r < 0 || r >= size || c < 0 || c >= size) continue;
          const inBox = dr >= 0 && dr <= 6 && dc >= 0 && dc <= 6;
          setF(r, c, inBox && (dr === 0 || dr === 6 || dc === 0 || dc === 6 || (dr >= 2 && dr <= 4 && dc >= 2 && dc <= 4)) ? 1 : 0);
        }
      };
      drawFinder(0, 0); drawFinder(0, size - 7); drawFinder(size - 7, 0);
      for (let i = 8; i < size - 8; i++) { setF(6, i, i % 2 === 0 ? 1 : 0); setF(i, 6, i % 2 === 0 ? 1 : 0); }
      for (const r of sp.align) for (const c of sp.align) {
        if ((r === 6 && c === 6) || (r === 6 && c === size - 7) || (r === size - 7 && c === 6)) continue;
        for (let dr = -2; dr <= 2; dr++) for (let dc = -2; dc <= 2; dc++) setF(r + dr, c + dc, Math.max(Math.abs(dr), Math.abs(dc)) !== 1 ? 1 : 0);
      }
      setF(size - 8, 8, 1);
      for (let i = 0; i <= 8; i++) { if (!isF[8][i]) setF(8, i, 0); if (!isF[i][8]) setF(i, 8, 0); }
      for (let i = size - 8; i < size; i++) { if (!isF[8][i]) setF(8, i, 0); if (!isF[i][8]) setF(i, 8, 0); }
      if (ver >= 7) {
        const vb = qrBchVersion(ver);
        for (let i = 0; i < 18; i++) {
          const bit = (vb >> i) & 1, a = Math.floor(i / 3), b = size - 11 + (i % 3);
          setF(a, b, bit); setF(b, a, bit);
        }
      }
      const allB = [];
      for (const b of inter) for (let i = 7; i >= 0; i--) allB.push((b >> i) & 1);
      let bi = 0, up = true;
      for (let col = size - 1; col >= 1; col -= 2) {
        if (col === 6) col--;
        for (let i = 0; i < size; i++) {
          const row = up ? size - 1 - i : i;
          for (const c of [col, col - 1]) if (!isF[row][c]) mat[row][c] = bi < allB.length ? allB[bi++] : 0;
        }
        up = !up;
      }
      const mFn = [
        (r, c) => (r + c) % 2 === 0, (r, c) => r % 2 === 0, (r, c) => c % 3 === 0, (r, c) => (r + c) % 3 === 0,
        (r, c) => (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0, (r, c) => ((r * c) % 2) + ((r * c) % 3) === 0,
        (r, c) => (((r * c) % 2) + ((r * c) % 3)) % 2 === 0, (r, c) => (((r + c) % 2) + ((r * c) % 3)) % 2 === 0,
      ];
      let best = null, bestP = Infinity;
      for (let m = 0; m < 8; m++) {
        const g = mat.map((row, r) => row.map((v, c) => (!isF[r][c] && mFn[m](r, c)) ? (v ^ 1) : v));
        const fb = qrBchFormat(m);
        for (let i = 0; i <= 5; i++) g[8][i] = (fb >> (14 - i)) & 1;
        g[8][7] = (fb >> 8) & 1; g[8][8] = (fb >> 7) & 1; g[7][8] = (fb >> 6) & 1;
        for (let i = 0; i <= 5; i++) g[5 - i][8] = (fb >> (5 - i)) & 1;
        for (let i = 0; i < 7; i++) g[size - 1 - i][8] = (fb >> (14 - i)) & 1;
        for (let i = 0; i < 8; i++) g[8][size - 8 + i] = (fb >> (7 - i)) & 1;
        let pen = 0, dark = 0;
        for (let r = 0; r < size; r++) {
          let rR = 1, rC = 1;
          for (let c = 0; c < size; c++) {
            if (g[r][c]) dark++;
            if (c > 0) {
              if (g[r][c] === g[r][c - 1]) { rR++; if (rR === 5) pen += 3; else if (rR > 5) pen++; } else rR = 1;
              if (g[c][r] === g[c - 1][r]) { rC++; if (rC === 5) pen += 3; else if (rC > 5) pen++; } else rC = 1;
            }
            if (r < size - 1 && c < size - 1 && g[r][c] === g[r][c + 1] && g[r][c] === g[r + 1][c] && g[r][c] === g[r + 1][c + 1]) pen += 3;
          }
        }
        pen += Math.floor(Math.abs(dark * 20 - size * size * 10) / (size * size)) * 10;
        if (pen < bestP) { bestP = pen; best = g; }
      }
      return best;
    }
    function buildQrSvg(text, px = 264) {
      const mat = generateQrMatrix(text);
      if (!mat) return '<div style="padding:24px;color:#888;font-size:12px;">链接过长，请直接复制链接访问</div>';
      const q = 4, n = mat.length, total = n + q * 2;
      // Render crisp integer-pixel PNG via offscreen canvas (pure #000 on #FFF, zero SVG sub-pixel seams, right-click copyable)
      try {
        const modPx = Math.max(8, Math.floor(540 / total));
        const dim = total * modPx;
        const cv = document.createElement('canvas');
        cv.width = dim; cv.height = dim;
        const ctx = cv.getContext('2d');
        ctx.fillStyle = '#FFFFFF';
        ctx.fillRect(0, 0, dim, dim);
        ctx.fillStyle = '#000000';
        for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
          if (mat[r][c]) ctx.fillRect((c + q) * modPx, (r + q) * modPx, modPx, modPx);
        }
        const cssScale = Math.max(5, Math.floor(px / total));
        const cssDim = total * cssScale;
        return `<img src="${cv.toDataURL('image/png')}" alt="扫码预览二维码" width="${cssDim}" height="${cssDim}" style="display:block;width:${cssDim}px;height:${cssDim}px;image-rendering:pixelated;border-radius:4px;" />`;
      } catch (e) {}
      let d = '';
      for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
        if (mat[r][c]) d += `M${c + q},${r + q}h1v1h-1z`;
      }
      const cssScale = Math.max(5, Math.floor(px / total));
      const cssDim = total * cssScale;
      return `<svg xmlns="http://www.w3.org/2000/svg" width="${cssDim}" height="${cssDim}" viewBox="0 0 ${total} ${total}" shape-rendering="crispEdges"><rect width="${total}" height="${total}" fill="#FFFFFF"/><path d="${d}" fill="#000000"/></svg>`;
    }
"""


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
        if slug == "2026-12-22-study-abroad-roi":
            (out_dir / "海荔留学_20261222_花几十万送孩子出国_公众号排版预览.html").write_text(
                standalone_preview, encoding="utf-8"
            )

        total_words, cjk_only = count_cjk_words(orig_html)
        t_id = str(art.get("theme", "navy"))
        if t_id not in article_builder.THEMES:
            t_id = "navy"
        t_obj = article_builder.THEMES[t_id]
        h_style = str(art.get("header_style", "xiumi_sprite"))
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
                "openingSubtitle": art.get("opening_subtitle", ""),
                "cover": extract_cover_url(art, cfg),
                "theme": t_id,
                "themeName": t_obj["name"],
                "themePrimary": t_obj["primary"],
                "headerStyle": h_style,
                "headerStyleName": article_builder.HEADER_STYLE_NAMES.get(h_style, h_style),
                "wordCount": total_words,
                "cjkCount": cjk_only,
                "bodyImages": count_body_images(art),
                "searchText": strip_for_search(art),
                "htmlOriginal": orig_html,
                "htmlEditorial": ed_html,
                "revOriginal": hashlib.sha1(orig_html.encode("utf-8")).hexdigest()[:10],
                "revEditorial": hashlib.sha1(ed_html.encode("utf-8")).hexdigest()[:10],
                "hasEditorialWarn": bool(ed_issues),
                "staleAfter": art.get("stale_after", ""),
                "staleNote": art.get("stale_note", ""),
                "relPath": f"outputs/{slug}/preview.html",
            }
        )

    records.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    credits_path = OUTPUTS_DIR / "IMAGE_CREDITS.json"
    free_gallery = json.loads(credits_path.read_text(encoding="utf-8")) if credits_path.exists() else []
    xiumi_mirror_path = OUTPUTS_DIR / "assets" / "xiumi_mirror" / "manifest.json"
    xiumi_mirror = json.loads(xiumi_mirror_path.read_text(encoding="utf-8")) if xiumi_mirror_path.exists() else {}
    starter_cover = (
        free_gallery[0]["url"]
        if free_gallery
        else "https://616699170yg-lgtm.github.io/haili-wechat-studio/outputs/2026-12-22-study-abroad-roi/images/fig1.jpg"
    )
    starter_cap = free_gallery[0]["caption"] if free_gallery else "图源：Ajay Suresh · CC BY 2.0"
    starter_art = {
        "title": "在这里输入新推文主标题（开启编辑后点击标题即可直接修改）",
        "category": "三大点",
        "theme": "navy",
        "header_style": "xiumi_sprite",
        "opening_style": "left_bar_note",
        "emphasis_style": "dashed_accent",
        "cta_style": "warm_pill",
        "eyebrow": "海荔留学深度观察 · 选校与规划",
        "opening_subtitle": "在这里写十二到十六字小标题",
        "hook": "“在这里输入二十五到二十八字的核心结论导语，一眼讲清重点。”",
        "cover": starter_cover,
        "blocks": [
            {
                "type": "paragraph",
                "lines": [
                    "在这里输入开篇第一段：先从家长或同学最关心的具体场景切入，把大家担心的痛点说透。",
                    "紧接着在第二段把视野打开，点出海外升学在学制、选课弹性、科研实践或求职通道上的实在利好。"
                ],
            },
            {"type": "section_header", "number": "01", "title": "第一部分章节标题：直接亮出核心判断"},
            {"type": "image", "src": starter_cover, "caption": starter_cap},
            {
                "type": "paragraph",
                "lines": [
                    "在这里展开第一部分的分析。需要插新图可以直接从桌面拖进任意两行之间，也可以点击上方工具栏插入强调卡、标签卡、表格或新章节。"
                ],
            },
            {
                "type": "quote_box",
                "lead": "重点提醒一句：",
                "text": "把最关键的申请条件、时间节点或选校建议放在卡片里，手机扫读一眼就能抓住重点。",
                "tone": "cream",
            },
            {"type": "section_header", "number": "02", "title": "第二部分章节标题：给出可落地的对比或方案"},
            {
                "type": "paragraph",
                "lines": ["在这里展开第二部分内容，结合真实政策口径与适用人群讲清怎么选。"],
            },
            {"type": "section_header", "number": "03", "title": "第三部分章节标题：下一步现在就能动手做的事"},
            {
                "type": "paragraph",
                "lines": ["在这里写收尾建议，引导家长或同学带着具体成绩单与目标方向进一步沟通。"],
            },
            {"type": "cta_line", "text": "欢迎大家咨询海荔高端留学"},
        ],
    }
    starter_orig, _ = article_builder.build_article_html(starter_art, cfg, "original")
    starter_ed, _ = article_builder.build_article_html(starter_art, cfg, "editorial")
    starter_ctx = article_builder.get_ctx(starter_art, cfg)
    sec_headers = {
        "original": {
            f"{i:02d}": article_builder.render_section_header(
                {"number": f"{i:02d}", "title": "在这里输入新章节标题"}, starter_ctx, "original"
            )
            for i in range(1, 6)
        },
        "editorial": {
            f"{i:02d}": article_builder.render_section_header(
                {"number": f"{i:02d}", "title": "在这里输入新章节标题"}, starter_ctx, "editorial"
            )
            for i in range(1, 6)
        },
    }
    data_payload = {
        "updatedAt": date.today().isoformat(),
        "brand": "海荔留学",
        "articleCount": len(records),
        "originalAuditedCount": 29,
        "articles": records,
        "themes": article_builder.THEMES,
        "cardTones": article_builder.CARD_TONES,
        "freeGallery": free_gallery,
        "xiumiMirror": xiumi_mirror,
        "offerHeader": cfg["assets"]["offer_header"]["url"],
        "starterTemplate": {
            "title": starter_art["title"],
            "category": starter_art["category"],
            "hook": starter_art["hook"],
            "openingSubtitle": starter_art["opening_subtitle"],
            "cover": starter_cover,
            "theme": "navy",
            "themeName": article_builder.THEMES["navy"]["name"],
            "themePrimary": article_builder.THEMES["navy"]["primary"],
            "htmlOriginal": starter_orig,
            "htmlEditorial": starter_ed,
        },
        "sectionHeaders": sec_headers,
        "specRows": [
            ["字体 (font-family)", "29/29 无显式字体（系统默认无衬线，无 Georgia）"],
            ["根容器", "16px / #3E3E3E (rgb 62,62,62) / justify / letter-spacing: 0px"],
            ["正文排版", "line-height: 2 / letter-spacing: 0.5px / padding: 0px 2px"],
            ["段间距机制", "每段 margin:0; padding:0; 段间 1 个空 <p>（实测 32px）"],
            ["片头小标题", "动图下方独立一行，16px 居中加粗 · 海荔蓝 #32436F"],
            ["文章字色", "原版炭黑 #3E3E3E / 海荔蓝 #32436F · 主题色只用于底色和装饰"],
            ["章节号 01–05", "原版雪碧图 / 独立 PNG + 20px #32436f 加粗标题"],
            ["重点强调", "#32436f 加粗 + 2px #ffca00 虚线/波浪下划线"],
            ["结尾固定 8 件套", "2026捷报 + 单行 10 张 Offer 轮播 + PNG 箭头 + 成功案例 + 授权 + 二维码名片 + 免责"],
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
  <link rel="icon" href="data:," />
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
      cursor: pointer;
      transition: border-color 0.16s ease, background 0.16s ease, transform 0.16s ease;
    }}
    .add-slot:hover {{
      border-color: var(--gold);
      background: #FDF9F0;
      transform: translateY(-2px);
    }}
    .wx-title-row {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 10px;
      margin: 0 0 8px;
    }}
    .wx-title-edit-btn {{
      flex-shrink: 0;
      margin-top: 2px;
      border: 1px solid #D8CEBC;
      background: #FAF6EE;
      color: var(--navy);
      border-radius: 5px;
      padding: 4px 9px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
      transition: background 0.14s ease, border-color 0.14s ease;
    }}
    .wx-title-edit-btn:hover {{
      background: #F3EAD7;
      border-color: var(--gold);
    }}
    #detail-title[contenteditable="true"] {{
      outline: 1.5px dashed rgba(201, 167, 112, 0.65);
      outline-offset: 3px;
      border-radius: 4px;
      cursor: text;
      transition: background 0.14s ease, outline-color 0.14s ease;
    }}
    #detail-title[contenteditable="true"]:hover {{
      background: #FFFDF8;
      outline-color: #C9A770;
    }}
    #detail-title[contenteditable="true"]:focus {{
      background: #FFFDF7;
      outline: 2px solid #32436F;
      outline-offset: 3px;
    }}
    .src-tabs {{
      display: flex;
      gap: 6px;
      margin-bottom: 10px;
    }}
    .src-tabs button {{
      border: 1px solid var(--border);
      background: #FAF9F6;
      color: var(--navy);
      padding: 6px 12px;
      border-radius: 6px;
      font-size: 12.5px;
      font-weight: 700;
      cursor: pointer;
    }}
    .src-tabs button.active {{
      background: var(--navy);
      border-color: var(--navy);
      color: #fff;
    }}
    .src-ta {{
      width: 100%;
      min-height: 260px;
      padding: 10px 12px;
      border: 1px solid #D5CFC4;
      border-radius: 6px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
      line-height: 1.55;
      color: #22262E;
      background: #FCFBF9;
      resize: vertical;
    }}
    .fmt-btn.unlocked-on {{
      background: #FCE8EB !important;
      border-color: #D95F3B !important;
      color: #9E2A1C !important;
      font-weight: 700;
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
    .detail-overlay.open {{ display: block; scroll-padding-top: var(--tools-height, 0px); }}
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
    }}
    .phone-frame {{
      min-width: 0;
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
      flex: 1 1 0%;
      min-width: 0;
      font-size: 20px;
      font-weight: 700;
      line-height: 1.45;
      color: #000000;
      margin: 0;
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
    .pub-date-pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 3px 9px;
      border-radius: 6px;
      background: rgba(255, 255, 255, 0.1);
      border: 1px solid rgba(255, 255, 255, 0.25);
      color: #fff;
      font-size: 12px;
      white-space: nowrap;
    }}
    .pub-date-pill input[type="date"] {{
      background: rgba(255, 255, 255, 0.94);
      color: #1E2E4F;
      border: 0;
      border-radius: 4px;
      padding: 2px 6px;
      font-size: 12px;
      font-weight: 600;
      font-family: inherit;
      cursor: pointer;
    }}
    .pub-date-pill button {{
      border: 1px solid rgba(201, 167, 112, 0.75);
      background: rgba(201, 167, 112, 0.22);
      color: #FDF0D8;
      border-radius: 4px;
      padding: 2px 6px;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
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
    .fmt-compact {{ display: none; }}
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
    .fmt-swatch[aria-pressed="true"] {{ outline: 2px solid var(--navy); outline-offset: 2px; }}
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
      outline: 2.5px dashed var(--gold);
      outline-offset: 4px;
      background: rgba(201, 167, 112, 0.04);
    }}
    img.hl-img-drop-target {{
      outline: 3px solid var(--gold) !important;
      outline-offset: 2px;
      box-shadow: 0 0 0 6px rgba(201, 167, 112, 0.25);
    }}
    .card.hl-card-drop-target {{
      outline: 3px solid var(--gold);
      outline-offset: 2px;
      box-shadow: 0 10px 28px rgba(201, 167, 112, 0.35);
    }}
    #drop-insert-line {{
      display: none;
      position: fixed;
      z-index: 96;
      height: 3px;
      background: var(--gold);
      border-radius: 3px;
      pointer-events: none;
      box-shadow: 0 0 8px rgba(201, 167, 112, 0.75);
    }}
    #drop-insert-line::before {{
      content: '在此处插入图片';
      position: absolute;
      right: 0;
      top: -22px;
      background: #1E2E4F;
      color: #FDF0D8;
      border: 1px solid var(--gold);
      font-size: 11px;
      font-weight: 700;
      padding: 1px 8px;
      border-radius: 999px;
      white-space: nowrap;
    }}
    .side-drop-zone {{
      margin-top: 8px;
      padding: 10px 8px;
      border: 1.5px dashed #C9A770;
      border-radius: 6px;
      background: #FBF8F2;
      color: #32436F;
      font-size: 11.5px;
      line-height: 1.5;
      text-align: center;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease;
    }}
    .side-drop-zone.active {{
      background: #FDF0D8;
      border-color: #1E2E4F;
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

    .qr-tabs {{
      display: flex;
      gap: 6px;
      margin-bottom: 14px;
    }}
    .qr-tabs button {{
      flex: 1;
      border: 1px solid #D5CFC4;
      background: #F6F4EF;
      color: var(--navy);
      padding: 7px 10px;
      border-radius: 6px;
      font-size: 12.5px;
      font-weight: 600;
      cursor: pointer;
    }}
    .qr-tabs button.active {{
      background: var(--navy);
      color: #fff;
      border-color: var(--navy);
    }}
    .qr-box {{
      display: flex;
      justify-content: center;
      align-items: center;
      padding: 16px;
      background: #FFFFFF;
      border: 1px solid #E5DFD3;
      border-radius: 10px;
      margin: 0 auto 12px;
      width: 262px;
      box-shadow: 0 4px 16px rgba(30, 46, 79, 0.08);
    }}
    .qr-url-box {{
      font-size: 11.5px;
      color: #555;
      background: #F6F4EF;
      border: 1px solid #E5DFD3;
      border-radius: 6px;
      padding: 8px 10px;
      word-break: break-all;
      line-height: 1.5;
      margin-bottom: 12px;
    }}
    .qr-draft-warn {{
      display: none;
      margin-bottom: 12px;
      padding: 8px 10px;
      border-radius: 6px;
      background: #FDF0D8;
      border: 1px solid #E4CD9E;
      color: #6E5320;
      font-size: 12px;
      line-height: 1.55;
    }}
    #phone-preview-bar {{
      display: none;
      position: fixed;
      left: 50%;
      bottom: 14px;
      transform: translateX(-50%);
      z-index: 120;
      background: rgba(30, 46, 79, 0.94);
      border: 1px solid rgba(201, 167, 112, 0.7);
      border-radius: 999px;
      padding: 5px 8px;
      gap: 6px;
      align-items: center;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.25);
    }}
    #phone-preview-bar button {{
      border: 0;
      background: transparent;
      color: rgba(255, 255, 255, 0.85);
      font-size: 12px;
      font-weight: 600;
      padding: 5px 10px;
      border-radius: 999px;
      cursor: pointer;
      white-space: nowrap;
    }}
    #phone-preview-bar button.active {{
      background: var(--gold);
      color: #1E2E4F;
    }}
    body.phone-preview-mode .detail-bar,
    body.phone-preview-mode #theme-strip,
    body.phone-preview-mode #fmt-bar,
    body.phone-preview-mode .side-panel,
    body.phone-preview-mode #sync-banner,
    body.phone-preview-mode #save-warning,
    body.phone-preview-mode .wx-title-edit-btn,
    body.phone-preview-mode .wx-word-bar,
    body.phone-preview-mode .wx-sub {{
      display: none !important;
    }}
    body.phone-preview-mode .detail-overlay {{
      background: #FFFFFF;
    }}
    body.phone-preview-mode .detail-stage {{
      padding: 0 0 76px;
      margin: 0 auto;
      max-width: 480px;
    }}
    body.phone-preview-mode .phone-frame {{
      width: 100%;
      max-width: 100%;
      border-radius: 0;
      box-shadow: none;
      padding: 18px 16px 32px;
    }}
    body.phone-preview-mode .phone-frame.editorial-pad {{
      padding: 18px 0px 32px;
    }}
    body.phone-preview-mode #phone-preview-bar {{
      display: flex;
    }}

    .side-panel {{
      width: 260px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 16px;
      box-shadow: var(--shadow);
      position: sticky;
      flex: 0 0 260px;
      top: calc(var(--tools-height, 0px) + 12px);
      max-height: calc(100vh - var(--tools-height, 0px) - 24px);
      overflow-y: auto;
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

    .cover-swap-btn {{
      position: absolute;
      right: 10px;
      bottom: 10px;
      padding: 4px 10px;
      border-radius: 5px;
      background: rgba(24, 34, 56, 0.86);
      color: #FDF0D8;
      border: 1px solid rgba(201, 167, 112, 0.75);
      font-size: 11.5px;
      font-weight: 700;
      cursor: pointer;
      opacity: 0.92;
      transition: transform 0.15s ease, background 0.15s ease;
    }}
    .cover-swap-btn:hover {{ background: #1E2E4F; transform: scale(1.03); }}
    .theme-pill-tag {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 2px 7px;
      border-radius: 4px;
      font-size: 11px;
      font-weight: 700;
      background: #F7F5F0;
      border: 1px solid #E2DDD3;
      color: #3E3E3E;
    }}
    .theme-strip {{
      background: #FFFFFF;
      border-bottom: 1px solid var(--border);
      padding: 8px 18px;
      box-shadow: 0 2px 8px rgba(30, 46, 79, 0.05);
    }}
    .theme-strip-inner {{
      max-width: 1120px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    .theme-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      color: #4A4A4A;
    }}
    .theme-row-label {{
      font-weight: 700;
      color: var(--navy);
      margin-right: 2px;
    }}
    .th-chip {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 3px 8px;
      border-radius: 999px;
      border: 1.5px solid #DDD8CE;
      background: #FAF9F6;
      font-size: 11.5px;
      font-weight: 600;
      color: #333;
      cursor: pointer;
      transition: all 0.14s ease;
    }}
    .th-chip:hover {{ border-color: #999; background: #FFF; }}
    .th-chip.active {{ border-color: #1E2E4F; background: #EEF2FA; font-weight: 700; box-shadow: 0 0 0 1px #1E2E4F; }}
    .th-dot {{ width: 11px; height: 11px; border-radius: 50%; display: inline-block; border: 1px solid rgba(0,0,0,0.18); }}
    .card-swatch {{
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 2px 7px;
      border-radius: 4px;
      border: 1px solid rgba(0,0,0,0.16);
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
    }}
    .card-swatch:hover {{ transform: translateY(-1px); box-shadow: 0 2px 5px rgba(0,0,0,0.1); }}
    #detail-content img[data-hl-img="1"] {{
      cursor: pointer;
      transition: outline 0.14s ease;
    }}
    #detail-content img[data-hl-img="1"]:hover,
    #detail-content img[data-hl-img="1"].hl-img-hover {{
      outline: 3px solid #C9A770;
      outline-offset: 2px;
    }}
    #detail-content [data-hl-card="1"].hl-card-selected {{
      outline: 2px dashed #C9A770;
      outline-offset: 3px;
    }}
    #img-action-bar {{
      position: fixed;
      z-index: 85;
      max-width: calc(100vw - 28px);
      display: none;
      flex-wrap: wrap;
      align-items: center;
      gap: 5px;
      padding: 5px 7px;
      background: rgba(24, 34, 56, 0.96);
      border: 1px solid #C9A770;
      border-radius: 7px;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
    }}
    #img-action-bar button {{
      border: 1px solid rgba(255,255,255,0.22);
      background: rgba(255,255,255,0.12);
      color: #FFFFFF;
      font-size: 11.5px;
      font-weight: 600;
      padding: 4px 8px;
      border-radius: 4px;
      cursor: pointer;
    }}
    #img-action-bar button.gold {{
      background: #C9A770;
      border-color: #C9A770;
      color: #1A253D;
      font-weight: 700;
    }}
    #img-action-bar button:hover {{ opacity: 0.92; }}
    .side-img-box {{
      margin-top: 12px;
      padding-top: 10px;
      border-top: 1px solid #EFECE5;
    }}
    .side-img-item {{
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 6px;
      margin-bottom: 6px;
      border: 1px solid #E6E1D8;
      border-radius: 6px;
      background: #FAF9F6;
    }}
    .side-img-item img {{
      width: 46px;
      height: 36px;
      object-fit: cover;
      border-radius: 4px;
      flex-shrink: 0;
      border: 1px solid #DDD;
    }}
    .gal-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(185px, 1fr));
      gap: 10px;
      margin-top: 12px;
    }}
    .gal-item {{
      border: 1px solid #E2DDD3;
      border-radius: 7px;
      overflow: hidden;
      background: #FAF9F6;
      cursor: pointer;
      transition: transform 0.14s ease, border-color 0.14s ease;
    }}
    .gal-item:hover {{
      transform: translateY(-2px);
      border-color: var(--navy);
      box-shadow: 0 6px 16px rgba(30,46,79,0.12);
    }}
    .gal-item img {{
      width: 100%;
      height: 118px;
      object-fit: cover;
      display: block;
    }}
    .gal-item-meta {{
      padding: 6px 8px;
      font-size: 11.5px;
      line-height: 1.4;
    }}
    .gal-item-meta strong {{ display: block; color: #222; margin-bottom: 2px; }}
    .gal-item-meta span {{ color: #777; font-size: 10.5px; }}

    #gal-custom-url {{ min-width: 0; }}
    #toggle-palette {{ display: none; }}
    @media (max-width: 1050px) {{
      .detail-stage {{ padding: 16px 12px 48px; gap: 14px; }}
      .side-panel {{ flex-basis: 248px; padding: 12px; }}
    }}
    @media (max-width: 719px) {{
      .detail-stage {{ flex-direction: column; align-items: center; padding: 12px 0 36px; }}
      .side-panel {{ position: static; flex: auto; width: 100%; max-height: none; }}
    }}
    @media (min-width: 601px) {{
      .fmt-bar {{ max-height: 32vh; overflow-y: auto; }}
    }}
    @media (max-width: 600px), (max-height: 480px) {{
      .detail-bar {{ position: static; }}
      .fmt-bar {{ max-height: none; overflow: visible; padding: 4px 8px; }}
      .fmt-compact {{ display: flex; align-items: center; gap: 6px; }}
      .fmt-compact .fmt-btn {{ height: 36px; min-width: 36px; }}
      #fmt-toggle {{ margin-left: auto; }}
      #fmt-toggle[aria-expanded="false"] .fmt-open-label,
      #fmt-toggle[aria-expanded="true"] .fmt-close-label {{ display: inline; }}
      #fmt-toggle[aria-expanded="true"] .fmt-open-label,
      #fmt-toggle[aria-expanded="false"] .fmt-close-label {{ display: none; }}
      .fmt-bar .fmt-inner {{ display: none; }}
      .fmt-bar[data-expanded="true"] .fmt-inner {{
        display: flex;
        position: absolute;
        inset-inline: 0;
        top: 100%;
        background: #FFFFFF;
        border-bottom: 1px solid var(--border);
        box-shadow: 0 6px 12px rgba(30, 46, 79, 0.12);
        max-height: 34vh;
        max-height: 34dvh;
        overflow-y: auto;
        overscroll-behavior-y: contain;
        padding: 8px;
      }}
    }}
    @media (max-width: 600px) {{
      .detail-bar, .theme-strip {{ padding: 8px; }}
      .detail-bar .btn, .seg button {{ padding: 6px 7px; font-size: 12px; }}
      .detail-left, .detail-right {{ gap: 5px; }}
      .modal-backdrop {{ padding: 10px; }}
      .modal {{ padding: 14px; }}
      .modal-head .mini-btn {{ flex-shrink: 0; }}
      .theme-row, .fmt-row {{ min-width: 0; }}
      .theme-row > div {{ max-width: 100%; }}
      .topbar {{ position: static; }}
      #toggle-palette {{ display: block; width: 100%; text-align: left; padding: 8px; }}
      #toggle-palette[aria-expanded="false"] + .theme-strip-inner {{ display: none; }}
      #toggle-palette[aria-expanded="true"] {{ margin-bottom: 8px; }}
    }}
    #detail-content[contenteditable="true"] .hl-blk-active {{
      outline: 1.5px dashed #4A90E2;
      outline-offset: 3px;
      border-radius: 4px;
    }}
    #block-insert-bar {{
      position: fixed;
      z-index: 65;
      display: none;
      align-items: center;
      gap: 2px;
      padding: 3px 6px;
      border-radius: 999px;
      background: rgba(24, 38, 66, 0.95);
      border: 1px solid rgba(201, 167, 112, 0.78);
      box-shadow: 0 5px 18px rgba(15, 25, 45, 0.28);
      font-size: 11px;
    }}
    #block-insert-bar button {{
      background: transparent;
      color: #FDF0D8;
      border: 0;
      padding: 3px 7px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
      line-height: 1.3;
    }}
    #block-insert-bar button:hover {{ background: rgba(201, 167, 112, 0.30); color: #fff; }}
    #block-insert-bar button.blk-del {{ color: #FFB4A8; }}
    #block-insert-bar button.blk-del:hover {{ background: rgba(220, 68, 55, 0.36); color: #fff; }}
    #block-insert-bar .blk-sep {{ width: 1px; height: 12px; background: rgba(255,255,255,0.2); margin: 0 2px; }}
    @media (max-width: 360px) {{
      .detail-stage .phone-frame {{ padding-left: 10px; padding-right: 10px; }}
      .detail-stage .phone-frame.editorial-pad {{ padding-inline: 0; }}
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
          <div class="brand-sub">多色系差异化版式 · 100% 免版权实拍配图（支持随时自换） · 在线访问 & 自动更新</div>
        </div>
      </div>
      <div class="top-actions">
        <input id="search-input" class="search-box" type="search" placeholder="搜标题 / 正文关键词..." />
        <button class="btn btn-gold" onclick="createNewCustomArticle()">＋ 新建图文</button>
        <button class="btn" onclick="openQrModal('home')">📱 扫码手机看</button>
        <button class="btn" onclick="openGalleryModal(null)">免版权实拍图库</button>
        <button class="btn" onclick="openBackupModal()">💾 备份/导入</button>
        <button class="btn" onclick="openSpec()">原版规范速查</button>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="kpi-strip" id="kpi-strip"></section>

    <div class="filter-bar">
      <div class="pills" id="filter-pills"></div>
      <div class="hint-text">每篇独立配色与版式 · 点任意配图或封面按钮可随时换成你自己的图</div>
    </div>

    <section class="grid" id="card-grid"></section>
  </main>

  <!-- Detail Reader Overlay -->
  <div class="detail-overlay" id="detail-overlay" role="dialog" aria-modal="true">
    <div class="detail-bar">
      <div class="detail-left">
        <button class="btn" onclick="closeDetail()">← 返回我的图文</button>
        <div class="seg" aria-label="排版样式切换">
          <button id="style-orig-btn" class="active" onclick="setStyleMode('original')">多色差异版式</button>
          <button id="style-ed-btn" onclick="setStyleMode('editorial')">海荔期刊体</button>
        </div>
        <div class="seg" aria-label="视口宽度切换">
          <button id="vp-mobile-btn" class="active" onclick="setViewport('mobile')">手机 390px</button>
          <button id="vp-desktop-btn" onclick="setViewport('desktop')">宽屏 718px</button>
        </div>
        <span class="top-word-pill" id="top-word-pill" title="正文字数（不含固定片尾案例免责字样，编辑时实时更新）">正文 -- 字</span>
        <label class="pub-date-pill" title="正文相对时间自动按此日期实时校准，默认取今天；可切换未来日期预览下周/下下周/一个月后的表述">
          <span>📅 拟发</span>
          <input type="date" id="pub-date-input" onchange="onPublishDateChange(this.value)" />
          <button type="button" id="pub-date-reset" onclick="resetPublishDate()" hidden>回今天</button>
        </label>
      </div>
      <div class="detail-right">
        <button class="btn" id="detail-edit-btn" onclick="toggleEdit()">开启直接编辑</button>
        <button class="btn" id="detail-reset-btn" style="display:none;" onclick="resetCurrentEdit()">还原默认稿</button>
        <button class="btn" onclick="openQrModal('article')">📱 扫码预览</button>
        <button class="btn" onclick="downloadStandalone()">下载单篇 .html</button>
        <button class="btn btn-gold" onclick="copyDetailRich()">一键复制富文本（粘进公众号）</button>
      </div>
    </div>

    <div class="theme-strip" id="theme-strip">
      <button id="toggle-palette" class="mini-btn" aria-controls="theme-palette" aria-expanded="false" onclick="togglePalette()">展开配色 · 整篇主题和卡片底色</button>
      <div class="theme-strip-inner" id="theme-palette">
        <div class="theme-row">
          <span class="theme-row-label">整篇主题色：</span>
          <div id="theme-chips-wrap" style="display:inline-flex;flex-wrap:wrap;gap:5px;align-items:center;"></div>
          <label class="th-chip" title="自选任意主题色" style="cursor:pointer;">
            <input type="color" id="custom-theme-pick" value="#32436F" style="width:16px;height:16px;border:0;padding:0;background:none;cursor:pointer;" oninput="applyCustomArticleTheme(this.value)" />
            <span>自选色</span>
          </label>
          <span class="fmt-sep"></span>
          <span class="theme-row-label" id="badge-lock-hint">章节角标 01–05 · 海荔原版已锁定</span>
        </div>
        <div class="theme-row">
          <span class="theme-row-label" id="card-tone-label">卡片换底色（先点正文某张卡片，或直接混搭）：</span>
          <div id="card-tones-wrap" style="display:inline-flex;flex-wrap:wrap;gap:5px;align-items:center;"></div>
          <label class="card-swatch" style="background:#fff;" title="自定义卡片底色，深色会自动调浅以保证文字清晰">
            <input type="color" id="custom-card-bg" value="#FAF5EC" style="width:14px;height:14px;border:0;padding:0;background:none;cursor:pointer;" oninput="applyCustomCardBg(this.value)" />
            <span>自选卡片色</span>
          </label>
          <button class="mini-btn" onclick="remixAllCardTones()" title="把本篇所有卡片自动混搭成暖米/淡金/薄荷绿/珊瑚杏等不同底色">一键混搭全篇卡片色</button>
        </div>
      </div>
    </div>

    <div class="fmt-bar" id="fmt-bar" aria-label="文字格式工具栏" data-expanded="false">
      <div class="fmt-compact">
        <button type="button" class="fmt-btn" aria-label="撤销" onmousedown="event.preventDefault()" onclick="execFmt('undo')">↩</button>
        <button type="button" class="fmt-btn" aria-label="重做" onmousedown="event.preventDefault()" onclick="execFmt('redo')">↪</button>
        <button type="button" class="fmt-btn" id="fmt-toggle" aria-controls="fmt-panel" aria-expanded="false" onmousedown="event.preventDefault()" onclick="toggleCompactFmt()">
          <span class="fmt-open-label">文字格式 ▾</span><span class="fmt-close-label">收起格式 ▴</span>
        </button>
      </div>
      <div class="fmt-inner" id="fmt-panel">
        <div class="fmt-row">
          <button class="fmt-btn" title="撤销" onmousedown="event.preventDefault()" onclick="execFmt('undo')">↩</button>
          <button class="fmt-btn" title="重做" onmousedown="event.preventDefault()" onclick="execFmt('redo')">↪</button>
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
          <button class="fmt-btn" id="btn-bold" title="加粗" onmousedown="event.preventDefault()" onclick="execFmt('bold')"><strong>B</strong></button>
          <button class="fmt-btn" id="btn-italic" title="斜体" onmousedown="event.preventDefault()" onclick="execFmt('italic')"><em>I</em></button>
          <button class="fmt-btn" id="btn-underline" title="切换下划线（Cmd+U）" onmousedown="event.preventDefault()" onclick="execFmt('underline')"><u>U</u></button>
          <button class="fmt-btn" id="btn-strike" title="删除线" onmousedown="event.preventDefault()" onclick="execFmt('strikeThrough')"><s>S</s></button>

          <span class="fmt-sep"></span>
          <span class="fmt-label">下划线</span>
          <button class="fmt-btn" id="btn-ul-solid" title="实线下划线" onmousedown="event.preventDefault()" onclick="applyUnderlineStyle('solid')" style="text-decoration:underline solid #32436F;text-decoration-thickness:2px;text-underline-offset:3px;">实线</button>
          <button class="fmt-btn" id="btn-ul-wavy" title="波浪下划线" onmousedown="event.preventDefault()" onclick="applyUnderlineStyle('wavy')" style="text-decoration:underline wavy #D95F3B;text-decoration-thickness:2px;text-underline-offset:3px;">波浪线</button>
          <button class="fmt-btn" id="btn-ul-dashed" title="虚线下划线" onmousedown="event.preventDefault()" onclick="applyUnderlineStyle('dashed')" style="text-decoration:underline dashed #C9A770;text-decoration-thickness:2px;text-underline-offset:3px;">虚线</button>
          <button class="fmt-btn" id="btn-ul-dotted" title="点状下划线" onmousedown="event.preventDefault()" onclick="applyUnderlineStyle('dotted')" style="text-decoration:underline dotted #32436F;text-decoration-thickness:2.5px;text-underline-offset:3px;">点线</button>
          <button class="fmt-btn" id="btn-ul-double" title="双实线下划线" onmousedown="event.preventDefault()" onclick="applyUnderlineStyle('double')" style="text-decoration:underline double #32436F;text-decoration-thickness:1.5px;text-underline-offset:3px;">双线</button>
          <button class="fmt-btn" id="btn-ul-marker" title="半高荧光底线（全机型稳定）" onmousedown="event.preventDefault()" onclick="applyUnderlineStyle('marker')" style="background:linear-gradient(transparent 56%, rgba(255,202,0,0.55) 56%);">荧光线</button>
          <button class="fmt-btn" id="btn-ul-none" title="取消选中文字的下划线" onmousedown="event.preventDefault()" onclick="applyUnderlineStyle('none')">无线</button>
          <span class="fmt-label" style="margin-left:2px;">线色</span>
          <button class="fmt-swatch" style="background:#FFCA00" data-ul-ink="#FFCA00" aria-pressed="true" title="下划线颜色：海荔琥珀黄 #FFCA00" onmousedown="event.preventDefault()" onclick="setUnderlineColor(this.dataset.ulInk)"></button>
          <button class="fmt-swatch" style="background:#32436F" data-ul-ink="#32436F" title="下划线颜色：海荔深蓝 #32436F" onmousedown="event.preventDefault()" onclick="setUnderlineColor(this.dataset.ulInk)"></button>
          <button class="fmt-swatch" style="background:#D95F3B" data-ul-ink="#D95F3B" title="下划线颜色：重点砖红 #D95F3B" onmousedown="event.preventDefault()" onclick="setUnderlineColor(this.dataset.ulInk)"></button>
          <button class="fmt-swatch" style="background:#3E3E3E" data-ul-ink="#3E3E3E" title="下划线颜色：原版炭黑 #3E3E3E" onmousedown="event.preventDefault()" onclick="setUnderlineColor(this.dataset.ulInk)"></button>
          <input type="color" id="fmt-ul-pick" class="fmt-color-pick" value="#FFCA00" title="自由选择任意下划线颜色" onfocus="pushFmtHistory()" oninput="setUnderlineColor(this.value, true)" />

          <span class="fmt-sep"></span>
          <button class="fmt-btn" id="btn-hl-dash" title="深蓝加粗 + 黄虚线" onmousedown="event.preventDefault()" onclick="applyPreset('dashed')" style="color:#32436f;border-bottom:2px dashed #ffca00;">黄虚线</button>
          <button class="fmt-btn" id="btn-hl-wavy-preset" title="深蓝加粗 + 黄波浪" onmousedown="event.preventDefault()" onclick="applyPreset('wavy')" style="color:#32436f;text-decoration:underline wavy #ffca00;text-underline-offset:2px;">黄波浪</button>
          <button class="fmt-btn" id="btn-hl-wave" title="海荔深蓝加粗 + 薄荷底" onmousedown="event.preventDefault()" onclick="applyPreset('mintbg')" style="background:#E2F4EE;color:#32436F;font-weight:700;">薄荷签</button>
          <button class="fmt-btn" id="btn-hl-gold" title="海荔深蓝加粗 + 淡金底" onmousedown="event.preventDefault()" onclick="applyPreset('goldbg')" style="background:#FDF0D8;color:#32436F;font-weight:700;">淡金底</button>
          <button class="fmt-btn" title="海荔深蓝加粗 + 樱粉底" onmousedown="event.preventDefault()" onclick="applyPreset('pinkbg')" style="background:#FCE8EB;color:#32436F;font-weight:700;">樱粉签</button>

          <span class="fmt-sep"></span>
          <span class="fmt-label">字色</span>
          <button class="fmt-swatch" style="background:#3E3E3E" data-ink="#3E3E3E" title="秀米原版炭黑 #3E3E3E" aria-label="原版炭黑" onmousedown="event.preventDefault()" onclick="applyColor(this.dataset.ink)"></button>
          <button class="fmt-swatch" style="background:#32436F" data-ink="#32436F" title="海荔深蓝 #32436F" aria-label="海荔深蓝" onmousedown="event.preventDefault()" onclick="applyColor(this.dataset.ink)"></button>
          <button class="fmt-swatch" style="background:#000000" data-ink="#000000" title="纯黑 #000000" aria-label="纯黑" onmousedown="event.preventDefault()" onclick="applyColor(this.dataset.ink)"></button>
          <button class="fmt-swatch" style="background:#8A8A8A" data-ink="#8A8A8A" title="图源浅灰 #8A8A8A" aria-label="图源浅灰" onmousedown="event.preventDefault()" onclick="applyColor(this.dataset.ink)"></button>
          <button class="fmt-swatch" style="background:#C9A770" data-ink="#C9A770" title="海荔鎏金 #C9A770" aria-label="海荔鎏金" onmousedown="event.preventDefault()" onclick="applyColor(this.dataset.ink)"></button>
          <button class="fmt-swatch" style="background:#D95F3B" data-ink="#D95F3B" title="重点砖红 #D95F3B" aria-label="重点砖红" onmousedown="event.preventDefault()" onclick="applyColor(this.dataset.ink)"></button>
          <input type="color" id="fmt-fg-pick" class="fmt-color-pick" value="#3E3E3E" title="自由选择任意文字颜色" onfocus="pushFmtHistory()" oninput="applyColor(this.value)" />

          <span class="fmt-sep"></span>
          <span class="fmt-label">底色</span>
          <button class="fmt-swatch" style="background:#FDF0D8" title="淡金底 #FDF0D8" onmousedown="event.preventDefault()" onclick="applyBg('#FDF0D8')"></button>
          <button class="fmt-swatch" style="background:#FFF1B8" title="荧光暖黄 #FFF1B8" onmousedown="event.preventDefault()" onclick="applyBg('#FFF1B8')"></button>
          <button class="fmt-swatch" style="background:#E2F4EE" title="薄荷绿底 #E2F4EE" onmousedown="event.preventDefault()" onclick="applyBg('#E2F4EE')"></button>
          <button class="fmt-swatch" style="background:#E8F2DF" title="茶豆绿底 #E8F2DF" onmousedown="event.preventDefault()" onclick="applyBg('#E8F2DF')"></button>
          <button class="fmt-swatch" style="background:#FDE8DC" title="珊瑚暖杏 #FDE8DC" onmousedown="event.preventDefault()" onclick="applyBg('#FDE8DC')"></button>
          <button class="fmt-swatch" style="background:#FCE8EB" title="樱砂浅粉 #FCE8EB" onmousedown="event.preventDefault()" onclick="applyBg('#FCE8EB')"></button>
          <button class="fmt-swatch" style="background:#E0F2F7" title="清爽冰青 #E0F2F7" onmousedown="event.preventDefault()" onclick="applyBg('#E0F2F7')"></button>
          <button class="fmt-swatch" style="background:#EFE8FA" title="丁香浅紫 #EFE8FA" onmousedown="event.preventDefault()" onclick="applyBg('#EFE8FA')"></button>
          <button class="fmt-swatch" style="background:#F5EFE4" title="暖米羊皮纸 #F5EFE4" onmousedown="event.preventDefault()" onclick="applyBg('#F5EFE4')"></button>
          <button class="fmt-swatch" style="background:#EAEFF8" title="雾蓝浅底 #EAEFF8" onmousedown="event.preventDefault()" onclick="applyBg('#EAEFF8')"></button>
          <input type="color" id="fmt-bg-pick" class="fmt-color-pick" value="#FDF0D8" title="自定义文字底色，深色会自动调浅" onfocus="pushFmtHistory()" oninput="applyBg(this.value)" />
          <button class="fmt-btn" title="清除背景底色" onmousedown="event.preventDefault()" onclick="applyBg('transparent')">无底</button>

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
          <button class="fmt-btn" id="btn-align-left" title="左对齐" onmousedown="event.preventDefault()" onclick="applyBlockProp('textAlign','left')">左</button>
          <button class="fmt-btn" id="btn-align-center" title="居中" onmousedown="event.preventDefault()" onclick="applyBlockProp('textAlign','center')">中</button>
          <button class="fmt-btn" id="btn-align-right" title="右对齐" onmousedown="event.preventDefault()" onclick="applyBlockProp('textAlign','right')">右</button>
          <button class="fmt-btn" id="btn-align-justify" title="两端对齐" onmousedown="event.preventDefault()" onclick="applyBlockProp('textAlign','justify')">齐</button>
          <button class="fmt-btn" id="btn-indent" title="切换段首缩进两字" onmousedown="event.preventDefault()" onclick="toggleBlockIndent()">缩进</button>

          <span class="fmt-sep"></span>
          <button class="fmt-btn" title="清除选中文字格式" onmousedown="event.preventDefault()" onclick="clearInlineFormat()">清除格式</button>
          <span class="fmt-sep"></span>
          <span class="fmt-label">插块</span>
          <button class="fmt-btn" title="在当前块下方插入正文段落" onmousedown="event.preventDefault()" onclick="insertXiumiModule('para')">＋段落</button>
          <button class="fmt-btn" title="在当前块下方插入海荔原版 01–05 章节角标与标题" onmousedown="event.preventDefault()" onclick="insertXiumiModule('section')">＋章节</button>
          <button class="fmt-btn" title="在当前块下方插入海荔强调引述卡" onmousedown="event.preventDefault()" onclick="insertXiumiModule('quote')">＋强调卡</button>
          <button class="fmt-btn" title="在当前块下方插入标签说明卡" onmousedown="event.preventDefault()" onclick="insertXiumiModule('label')">＋标签卡</button>
          <button class="fmt-btn" title="在当前块下方插入三列对比表格（支持增删行）" onmousedown="event.preventDefault()" onclick="insertXiumiModule('table')">＋表格</button>
          <button class="fmt-btn" title="在当前块下方插入本地图片" onmousedown="event.preventDefault()" onclick="insertXiumiModule('img')">＋图片</button>
          <button class="fmt-btn" title="在当前块下方插入极简分割线" onmousedown="event.preventDefault()" onclick="insertXiumiModule('divider')">＋分割线</button>
          <span class="fmt-sep"></span>
          <button class="fmt-btn" id="btn-unlock-all" title="默认保护片头动图、01–05角标和片尾8件套防误删；切换为全篇解锁后可自由修改或替换任意头尾图片与文字" onmousedown="event.preventDefault()" onclick="toggleUnlockAll()">🔒 头尾保护</button>
          <button class="fmt-btn" id="btn-open-source" title="粘贴外部秀米/AI HTML 排版块，或直接编辑整篇源码" onmousedown="event.preventDefault()" onclick="openSourceModal('snippet')">&lt;/&gt; 源码/贴块</button>
        </div>

        <div class="fmt-readout" id="fmt-readout">
          <strong>当前格式：</strong><span class="fmt-chip">点击或选中正文任意文字，实时显示字号 / 字体 / 颜色 / 字距 / 行距</span>
        </div>
      </div>
    </div>

    <div id="save-warning" role="alert" hidden style="max-width:740px;margin:12px auto 0;padding:10px 14px;border-radius:6px;background:#FCE8EB;color:#32436F;font-size:13px;">
      <strong id="save-warning-text"></strong>
      <button class="mini-btn" onclick="downloadStandalone()">下载当前稿</button>
      <button class="mini-btn" id="save-retry" onclick="persistCurrentEdit()">重试保存</button>
      <button class="mini-btn" id="save-conflict-back" hidden onclick="closeDetail()">返回列表</button>
    </div>
    <div id="sync-banner" style="display:none;max-width:740px;margin:14px auto -8px;padding:10px 14px;border-radius:6px;background:#FDF0D8;border:1px solid #E4CD9E;color:#6E5320;font-size:13px;align-items:center;justify-content:space-between;gap:12px;">
      <span>默认底稿有更新，你的本机草稿未被替换。建议先复制或下载备份，再按需还原最新底稿。</span>
      <button class="mini-btn primary" onclick="resetCurrentEdit()">还原最新底稿</button>
    </div>
    <div id="stale-banner" style="display:none;max-width:740px;margin:14px auto -8px;padding:10px 14px;border-radius:6px;background:#FDECEC;border:1px solid #EAB5B5;color:#7C2424;font-size:13px;align-items:center;justify-content:space-between;gap:12px;">
      <span id="stale-banner-text"></span>
    </div>

    <div class="detail-stage">
      <div class="phone-frame" id="phone-frame">
        <div class="wx-header">
          <div class="wx-title-row">
            <h1 class="wx-title" id="detail-title" spellcheck="false"></h1>
            <button type="button" class="wx-title-edit-btn" id="detail-title-edit-btn" onclick="focusDetailTitleEdit()" title="点击直接修改文章主标题（回车完成，自动保存）">✏️ 改标题</button>
          </div>
          <div class="wx-word-bar" id="detail-word-bar"></div>
          <p class="wx-sub" id="detail-sub"></p>
        </div>
        <div id="detail-content"></div>
      </div>

      <aside class="side-panel">
        <h3>本篇信息与配图管理</h3>
        <div class="info-row"><span>发布日期</span><strong id="info-date"></strong></div>
        <div class="info-row"><span>结构分类</span><strong id="info-cat"></strong></div>
        <div class="info-row"><span>当前配色</span><strong id="info-theme"></strong></div>
        <div class="info-row"><span>正文字数</span><strong id="info-words"></strong></div>
        <div class="info-row"><span>含标点字符</span><strong id="info-chars"></strong></div>
        <div class="info-row"><span>正文配图</span><strong id="info-imgs"></strong></div>
        <div class="info-row"><span>当前状态</span><strong id="info-status"></strong></div>

        <div class="side-img-box">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <strong style="font-size:12.5px;color:var(--navy);">本篇配图（一键换你自己的图）</strong>
          </div>
          <div id="side-img-list"></div>
          <div style="display:flex;gap:6px;margin-top:6px;">
            <button class="mini-btn primary" style="flex:1;" onclick="triggerAddNewImage('local')">+ 传本地图</button>
            <button class="mini-btn" style="flex:1;" onclick="triggerAddNewImage('gallery')">+ 选免版权库</button>
          </div>
          <div class="side-drop-zone" id="side-drop-zone" onclick="triggerAddNewImage('local')">
            <strong>支持直接拖图到正文任意一行</strong><br />
            拖到文字行间 = 精准插图 · 拖到配图中间 = 直接换图
          </div>
        </div>

        <div class="side-actions">
          <input type="file" id="img-file-input" accept="image/*" multiple style="display:none;" />
          <input type="file" id="cover-only-input" accept="image/*" style="display:none;" />
          <button class="btn btn-light" id="side-toggle-status" onclick="toggleCurrentStatus()">标记为已发布</button>
          <button class="btn btn-light" onclick="duplicateCurrentAsNewArticle()">📋 复制本篇为新图文</button>
          <button class="btn btn-light" onclick="openQrModal('article')">📱 手机扫码预览本篇</button>
          <button class="btn btn-light" onclick="openTitleEditModal(currentArticle && currentArticle.id)">✏️ 修改文章标题</button>
          <button class="btn btn-light" onclick="copyDetailTitle()">复制文章标题</button>
          <button class="btn btn-light" onclick="copyCoverUrl()">复制首图链接</button>
          <button class="btn btn-light" onclick="copyDetailSource()">复制纯 HTML 源码</button>
          <button class="btn btn-light" onclick="openSourceModal('full')">&lt;/&gt; 编辑源码 / 贴秀米块</button>
        </div>

        <div class="side-tip">
          <strong>换图 4 种方式任选：</strong><br />
          1. 鼠标移到正文配图上 → 点 <strong>本地换图 / 免版权图库 / 贴链接</strong>；<br />
          2. 直接把电脑里的图片<strong>拖到现有图片上</strong>；<br />
          3. 点一下正文图片后直接 <strong>Ctrl+V / Cmd+V</strong> 粘贴截图；<br />
          4. 去免版权站找图：<a href="https://unsplash.com" target="_blank" rel="noopener">Unsplash</a> · <a href="https://www.pexels.com/zh-cn/" target="_blank" rel="noopener">Pexels</a> · <a href="https://pixabay.com/zh/" target="_blank" rel="noopener">Pixabay</a>。
        </div>
      </aside>
    </div>
  </div>

  <!-- Floating Image Action Bar (External to #detail-content so never copied into WeChat) -->
  <div id="img-action-bar">
    <button class="gold" onclick="imgBarPickLocal()">📁 本地换图</button>
    <button class="gold" onclick="imgBarOpenGallery()">🖼️ 免版权图库</button>
    <button onclick="imgBarPasteUrl()">🔗 贴链接</button>
    <button onclick="imgBarInsertBelow()">➕ 下方加图</button>
    <button onclick="imgBarDelete()">🗑️ 删图</button>
  </div>

  <!-- Free Copyright-Safe Real Photo Gallery Modal -->
  <div class="modal-backdrop" id="gallery-modal" onclick="if(event.target===this) closeGalleryModal()">
    <div class="modal" style="max-width:880px;">
      <div class="modal-head">
        <div>
          <h2 id="gal-modal-title">免版权实拍图库（100% 开放商业授权 · 零 AI 图）</h2>
          <div id="gal-help" style="font-size:12px;color:#666;margin-top:3px;"></div>
        </div>
        <button class="mini-btn" onclick="closeGalleryModal()">关闭</button>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;padding-bottom:10px;border-bottom:1px solid #EEE;">
        <div style="display:flex;flex-wrap:wrap;gap:6px;" id="gal-cat-pills"></div>
        <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:12px;">
          <button id="gal-local" class="mini-btn primary" onclick="galUploadLocal()">📁 从电脑选本地图片</button>
          <a class="mini-btn" style="text-decoration:none;" href="https://unsplash.com/s/photos/university-campus" target="_blank" rel="noopener">去 Unsplash 搜图 ↗</a>
          <a class="mini-btn" style="text-decoration:none;" href="https://www.pexels.com/zh-cn/search/%E5%A4%A7%E5%AD%A6/" target="_blank" rel="noopener">去 Pexels 搜图 ↗</a>
          <a class="mini-btn" style="text-decoration:none;" href="https://pixabay.com/zh/images/search/%E5%A4%A7%E5%AD%A6/" target="_blank" rel="noopener">去 Pixabay 搜图 ↗</a>
        </div>
      </div>
      <div style="display:flex;gap:8px;margin-top:10px;">
        <input id="gal-custom-url" type="url" placeholder="也可在此粘贴任意免版权图片或秀米图库链接（https://...）" style="flex:1;padding:7px 10px;border:1px solid #D5CFC4;border-radius:6px;font-size:12.5px;" />
        <button class="mini-btn primary" onclick="galApplyUrlInput()">用此链接换图</button>
      </div>
      <div class="gal-grid" id="gal-grid"></div>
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

  <!-- Source Editor & External Xiumi Snippet Modal -->
  <div class="modal-backdrop" id="source-modal" onclick="if(event.target===this) closeSourceModal()">
    <div class="modal" style="max-width:780px;">
      <div class="modal-head">
        <div>
          <h2>&lt;/&gt; 贴秀米外部排版块 / 编辑 HTML 源码</h2>
          <div style="font-size:12px;color:#666;margin-top:3px;">自动过滤危险脚本、完整保留微信公众号内联排版样式，支持 Cmd+Z 一键撤销</div>
        </div>
        <button class="mini-btn" onclick="closeSourceModal()">关闭</button>
      </div>
      <div class="src-tabs">
        <button type="button" id="src-tab-snippet" class="active" onclick="switchSourceTab('snippet')">① 贴秀米 / 外部 HTML 块（插入当前位置）</button>
        <button type="button" id="src-tab-full" onclick="switchSourceTab('full')">② 整篇 HTML 源码直改</button>
      </div>
      <div id="src-pane-snippet">
        <p style="margin:0 0 8px;font-size:12.5px;color:#555;line-height:1.6;">将秀米、135 或 AI 生成的任意一段 HTML 代码粘进下方，点「插入到正文」即可插到当前选中区块下方（未选中区块则插在结尾上方）：</p>
        <textarea id="src-snippet-ta" class="src-ta" placeholder="粘贴 <section style=&quot;...&quot;>...</section> 或任意微信公众号 HTML 片段..."></textarea>
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:10px;">
          <button class="mini-btn" onclick="document.getElementById('src-snippet-ta').value=''">清空</button>
          <button class="mini-btn primary" style="padding:7px 16px;" onclick="insertSanitizedSnippet()">插入到正文</button>
        </div>
      </div>
      <div id="src-pane-full" style="display:none;">
        <p style="margin:0 0 8px;font-size:12.5px;color:#555;line-height:1.6;">下方为当前篇的完整干净 HTML 源码，可直接修改任意文字、色值、边距或图片链接后点「应用源码修改」：</p>
        <textarea id="src-full-ta" class="src-ta" style="min-height:340px;"></textarea>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:10px;">
          <button class="mini-btn" onclick="copyDetailSource()">复制纯 HTML 源码</button>
          <div style="display:flex;gap:8px;">
            <button class="mini-btn" onclick="closeSourceModal()">取消</button>
            <button class="mini-btn primary" style="padding:7px 16px;" onclick="applyFullSourceEdit()">应用源码修改</button>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- Local Edits & Custom Articles JSON Backup / Restore Modal -->
  <div class="modal-backdrop" id="backup-modal" onclick="if(event.target===this) closeBackupModal()">
    <div class="modal" style="max-width:520px;">
      <div class="modal-head">
        <div>
          <h2>💾 工作台本地修改 & 新建图文备份迁移</h2>
          <div style="font-size:12px;color:#666;margin-top:3px;">一键导出你在浏览器里修改过的草稿、发布状态与新建图文，换电脑也能随时导入接着改</div>
        </div>
        <button class="mini-btn" onclick="closeBackupModal()">关闭</button>
      </div>
      <div id="backup-summary" style="padding:12px 14px;background:#FAF7F0;border:1px solid #E6DEC8;border-radius:6px;font-size:13px;line-height:1.7;color:#32436F;margin-bottom:14px;"></div>
      <div style="display:flex;flex-wrap:wrap;gap:10px;">
        <button class="btn btn-gold" style="flex:1;justify-content:center;" onclick="exportStudioBackupJson()">⬇ 导出全部修改 (.json)</button>
        <button class="btn" style="flex:1;justify-content:center;background:#1E2E4F;border-color:#1E2E4F;" onclick="document.getElementById('backup-file-input').click()">⬆ 导入备份文件 (.json)</button>
        <input type="file" id="backup-file-input" accept=".json,application/json" style="display:none;" onchange="importStudioBackupFile(this)" />
      </div>
    </div>
  </div>

  <!-- QR Mobile Preview Modal -->
  <div class="modal-backdrop" id="qr-modal" onclick="if(event.target===this) closeQrModal()">
    <div class="modal" style="max-width:420px;">
      <div class="modal-head">
        <div>
          <h2 id="qr-modal-title">📱 手机扫码预览</h2>
          <div style="font-size:12px;color:#666;margin-top:3px;">微信「扫一扫」或手机相机扫描，直接看真实手机排版效果</div>
        </div>
        <button class="mini-btn" onclick="closeQrModal()">关闭</button>
      </div>
      <div class="qr-tabs" id="qr-tabs">
        <button id="qr-tab-article" class="active" onclick="setQrScope('article')">当前篇 · 手机纯净预览</button>
        <button id="qr-tab-home" onclick="setQrScope('home')">工作台总览（全部图文）</button>
      </div>
      <div class="qr-box" id="qr-svg-wrap"></div>
      <div class="qr-draft-warn" id="qr-draft-warn">
        提示：你刚在本机手改或拖入的本地图片仅保存在当前电脑浏览器里，手机扫码看到的是线上已同步版本。
      </div>
      <div class="qr-url-box" id="qr-url-text"></div>
      <div style="display:flex;gap:8px;">
        <button class="mini-btn primary" style="flex:1;padding:8px 10px;" onclick="copyQrUrl()">复制预览链接</button>
        <a id="qr-open-link" class="mini-btn" style="flex:1;padding:8px 10px;text-align:center;text-decoration:none;" target="_blank" rel="noopener">新窗口打开 ↗</a>
      </div>
    </div>
  </div>

  <!-- Title Quick Edit Modal -->
  <div class="modal-backdrop" id="title-modal" onclick="if(event.target===this) closeTitleEditModal()">
    <div class="modal" style="max-width:560px;">
      <div class="modal-head">
        <div>
          <h2>✏️ 修改文章标题</h2>
          <div style="font-size:12px;color:#666;margin-top:3px;">保存后将同步更新卡片标题、详情页主标题、一键复制标题与单篇 .html 导出</div>
        </div>
        <button class="mini-btn" onclick="closeTitleEditModal()">关闭</button>
      </div>
      <div style="display:flex;flex-direction:column;gap:10px;">
        <textarea id="title-modal-input" rows="3" style="width:100%;box-sizing:border-box;padding:10px 12px;border:1.5px solid #D8CEBC;border-radius:6px;font-size:15px;font-weight:700;line-height:1.5;color:#1E2E4F;font-family:inherit;resize:vertical;" placeholder="输入微信公众号推文主标题..."></textarea>
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#666;">
          <span>提示：在详情页也可直接单击主标题原地修改</span>
          <span id="title-modal-counter">当前 0 字（公众号上限 64 字）</span>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:4px;">
          <button type="button" class="mini-btn" id="title-modal-reset" onclick="resetTitleFromModal()">恢复默认原题</button>
          <div style="display:flex;gap:8px;">
            <button type="button" class="mini-btn" onclick="closeTitleEditModal()">取消</button>
            <button type="button" class="mini-btn primary" style="padding:7px 16px;" onclick="saveTitleFromModal()">保存新标题</button>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- Phone Clean Preview Bottom Switcher -->
  <div id="phone-preview-bar">
    <button id="pp-orig-btn" class="active" onclick="setStyleMode('original'); syncPhoneBar();">多色差异版</button>
    <button id="pp-ed-btn" onclick="setStyleMode('editorial'); syncPhoneBar();">海荔期刊体</button>
    <button id="pp-retry-img-btn" style="display:none;background:#C9A770;color:#1E2E4F;" onclick="retryBrokenPreviewImages()">重试图片</button>
    <button id="pp-all-btn" onclick="exitPhonePreviewMode()">全部图文 ↗</button>
  </div>

  <!-- Xiumi-style Block Floating Action Bar (Edit mode only, outside editable content) -->
  <div id="block-insert-bar" aria-label="区块操作栏">
    <button type="button" title="在此区块上方插入空行" onmousedown="event.preventDefault()" onclick="quickInsertAroundBlock('before')">前空行</button>
    <button type="button" title="在此区块下方插入空行" onmousedown="event.preventDefault()" onclick="quickInsertAroundBlock('after')">后空行</button>
    <button type="button" title="在此区块下方插入本地图片" onmousedown="event.preventDefault()" onclick="insertImageBelowBlock()">＋插图</button>
    <span class="blk-sep" id="blk-tbl-sep" style="display:none;"></span>
    <button type="button" id="blk-row-add" style="display:none;color:#A8F0C6;" title="在当前表格行下方新增一行" onmousedown="event.preventDefault()" onclick="addTableRowBelow()">＋加行</button>
    <button type="button" id="blk-row-del" style="display:none;color:#FFD0A8;" title="删除当前表格行" onmousedown="event.preventDefault()" onclick="deleteActiveTableRow()">－删行</button>
    <span class="blk-sep"></span>
    <button type="button" title="上移此区块" onmousedown="event.preventDefault()" onclick="moveActiveBlock(-1)">↑</button>
    <button type="button" title="下移此区块" onmousedown="event.preventDefault()" onclick="moveActiveBlock(1)">↓</button>
    <button type="button" title="复制此区块到下方" onmousedown="event.preventDefault()" onclick="duplicateActiveBlock()">复制</button>
    <button type="button" class="blk-del" title="删除此区块（Cmd+Z 可撤销）" onmousedown="event.preventDefault()" onclick="deleteActiveBlock()">删除</button>
  </div>

  <div id="drop-insert-line"></div>
  <div class="drop-banner" id="drop-banner">松开即可在金线位置插入图片（拖到配图中间直接替换）</div>
  <div id="toast">已复制</div>

  <script type="application/json" id="studio-data">{data_json}</script>
  <script>
    const STUDIO = JSON.parse(document.getElementById('studio-data').textContent);
    const STATUS_KEY = 'haili_wechat_studio_status_v1';
    const EDITS_KEY = 'haili_wechat_studio_edits_v1';
    const TITLE_KEY = 'haili_wechat_studio_titles_v1';
    const CUSTOM_ARTICLES_KEY = 'haili_wechat_custom_articles_v1';
    const FILTERS = ['待发布', '三大点', '四大点', '五大点', '已发布'];
    window.__hlUnlockAll = false;

    function sanitizeWeChatHtml(rawHtml) {{
      const doc = new DOMParser().parseFromString(String(rawHtml || ''), 'text/html');
      doc.querySelectorAll('script, style, iframe, frame, frameset, object, embed, applet, form, input, button, textarea, select, option, meta, link, base, noscript, template, foreignobject, animate, set, animatetransform, animatemotion, use, math').forEach(n => n.remove());
      doc.body.querySelectorAll('*').forEach(el => {{
        Array.from(el.attributes).forEach(attr => {{
          const name = attr.name.toLowerCase();
          const val = String(attr.value || '');
          const cleanVal = val.replace(/[\\u0000-\\u0020\\u007f]+/g, '').toLowerCase();
          if (name.startsWith('on') || name === 'srcdoc' || name === 'formaction' || name === 'srcset' || name === 'contenteditable' || name === 'data-hl-ui-locked') {{
            el.removeAttribute(attr.name);
            return;
          }}
          if (['href', 'src', 'xlink:href', 'action', 'poster', 'background'].includes(name)) {{
            const okDataImg = /^data:image\\/(png|jpe?g|gif|webp|bmp|avif);base64,/i.test(cleanVal);
            if (cleanVal.startsWith('javascript:') || cleanVal.startsWith('vbscript:') ||
                (cleanVal.startsWith('data:') && !okDataImg)) {{
              el.removeAttribute(attr.name);
              return;
            }}
          }}
          if (name === 'style') {{
            if (/expression\\s*\\(|javascript\\s*:|vbscript\\s*:|-moz-binding|behavior\\s*:/i.test(val)) {{
              el.setAttribute('style', val.replace(/expression\\s*\\([^)]*\\)|javascript\\s*:[^;]*|vbscript\\s*:[^;]*|-moz-binding\\s*:[^;]*|behavior\\s*:[^;]*/gi, ''));
            }}
          }}
        }});
      }});
      return doc.body.innerHTML;
    }}

    // ===== Unlimited Browser Storage Engine (IndexedDB + Instant Memory Cache + Legacy localStorage Migration) =====
    const IDB_NAME = 'haili_wechat_studio_idb_v1';
    const IDB_STORE = 'kv';
    const ALL_STORE_KEYS = [CUSTOM_ARTICLES_KEY, EDITS_KEY, STATUS_KEY, TITLE_KEY];
    const memStore = new Map();
    const memCorrupt = new Set();
    const dirtyBeforeIdb = new Set();
    let idbDb = null;
    let idbAvailable = typeof indexedDB !== 'undefined';
    let idbWriteChain = Promise.resolve();

    function hlCloneVal(v) {{
      if (v === undefined || v === null) return v;
      try {{ return structuredClone(v); }} catch (_) {{ return JSON.parse(JSON.stringify(v)); }}
    }}

    // Synchronous frame-0 bootstrap from localStorage (when present and non-overflowed)
    for (const k of ALL_STORE_KEYS) {{
      try {{
        const raw = localStorage.getItem(k);
        if (raw !== null) {{
          memStore.set(k, JSON.parse(raw));
        }}
      }} catch (_) {{
        memCorrupt.add(k);
      }}
    }}

    function openStudioIdb() {{
      if (!idbAvailable) return Promise.resolve(null);
      if (idbDb) return Promise.resolve(idbDb);
      return new Promise(resolve => {{
        try {{
          const req = indexedDB.open(IDB_NAME, 1);
          req.onupgradeneeded = () => {{
            const db = req.result;
            if (!db.objectStoreNames.contains(IDB_STORE)) db.createObjectStore(IDB_STORE);
          }};
          req.onsuccess = () => {{ idbDb = req.result; resolve(idbDb); }};
          req.onerror = () => {{ idbAvailable = false; resolve(null); }};
        }} catch (_) {{
          idbAvailable = false;
          resolve(null);
        }}
      }});
    }}

    function queueIdbPut(key, clonedVal, ts = Date.now()) {{
      if (!idbAvailable) return Promise.resolve(false);
      idbWriteChain = idbWriteChain.then(() => openStudioIdb()).then(db => {{
        if (!db) return false;
        return new Promise(resolve => {{
          try {{
            const tx = db.transaction(IDB_STORE, 'readwrite');
            tx.objectStore(IDB_STORE).put({{ __hlWrapped: 1, ts, val: clonedVal }}, key);
            tx.oncomplete = () => resolve(true);
            tx.onerror = () => resolve(false);
            tx.onabort = () => resolve(false);
          }} catch (_) {{
            resolve(false);
          }}
        }});
      }});
      return idbWriteChain;
    }}
    window.__hlFlushStorage = () => idbWriteChain;

    function hlReadStore(key, fallbackVal) {{
      if (memCorrupt.has(key)) return undefined;
      if (!memStore.has(key)) return hlCloneVal(fallbackVal);
      return hlCloneVal(memStore.get(key));
    }}

    function hlWriteStore(key, val, errToast) {{
      const cloned = hlCloneVal(val);
      const ts = Date.now();
      memStore.set(key, cloned);
      memCorrupt.delete(key);
      dirtyBeforeIdb.add(key);
      let lsSaved = false;
      try {{
        const ser = JSON.stringify(cloned);
        if (ser.length < 1800000) {{
          localStorage.setItem(key, ser);
          localStorage.setItem(key + '__ts', String(ts));
          localStorage.removeItem(key + '__idb_only');
          lsSaved = true;
        }} else if (idbAvailable) {{
          localStorage.removeItem(key);
          localStorage.setItem(key + '__ts', String(ts));
          localStorage.setItem(key + '__idb_only', '1');
        }}
      }} catch (_) {{
        if (idbAvailable) {{
          try {{
            localStorage.removeItem(key);
            localStorage.setItem(key + '__ts', String(ts));
            localStorage.setItem(key + '__idb_only', '1');
          }} catch (_2) {{}}
        }}
      }}
      if (idbAvailable) {{
        queueIdbPut(key, cloned, ts);
        return true;
      }}
      if (!lsSaved && errToast) showToast(errToast);
      return lsSaved;
    }}

    function loadCustomArticles() {{
      const arr = hlReadStore(CUSTOM_ARTICLES_KEY, []);
      return Array.isArray(arr) ? arr.filter(x => x && typeof x.id === 'string' && typeof x.htmlOriginal === 'string') : [];
    }}
    function saveCustomArticles(list) {{
      return hlWriteStore(CUSTOM_ARTICLES_KEY, list, '新建图文未能保存，请检查浏览器存储权限');
    }}
    function hydrateCustomArticles() {{
      const builtIns = STUDIO.articles.filter(a => !a.isCustom);
      const customs = loadCustomArticles().map(c => ({{ ...c, isCustom: true }}));
      STUDIO.articles = [...customs, ...builtIns];
    }}
    hydrateCustomArticles();

    let activeFilter = '待发布';
    let searchQuery = '';
    let currentArticle = null;
    let currentStyle = 'original';
    let currentViewport = 'mobile';
    let saveTimer = null;
    let savedSnapshot = '';
    let uneditedSnapshot = null;
    let storedDraftSnapshot = 'null';
    let draftConflict = false;
    let saveFailed = false;

    function loadStoredMap(key, forWrite) {{
      const map = hlReadStore(key, {{}});
      if (map && typeof map === 'object' && !Array.isArray(map)) return map;
      // A failed read must not turn the next write into a wipe of every article.
      if (forWrite) showToast('无法读取本地记录，未覆盖原有数据');
      return forWrite ? null : {{}};
    }}
    function isUsableDraft(entry) {{
      return !!entry && typeof entry.html === 'string' && entry.html.trim().length > 0;
    }}
    function loadEdits(forWrite = false) {{
      const map = loadStoredMap(EDITS_KEY, forWrite);
      // Ignore broken rows in the UI only. Never serialize a filtered map back to storage.
      if (forWrite) return map;
      return Object.fromEntries(Object.entries(map).filter(([, value]) => isUsableDraft(value)));
    }}
    function saveEdits(map) {{
      return hlWriteStore(EDITS_KEY, map, '未保存：浏览器存储不可用或空间不足，请先备份修改');
    }}
    function editKey(id, mode) {{ return `${{id}}::${{mode}}`; }}
    function getSavedEdit(art, mode) {{
      return loadEdits()[editKey(art.id, mode)] || null;
    }}
    function loadTitles(forWrite = false) {{
      const map = loadStoredMap(TITLE_KEY, forWrite);
      if (forWrite) return map;
      return Object.fromEntries(
        Object.entries(map || {{}}).filter(([, v]) => typeof v === 'string' && v.trim().length > 0)
      );
    }}
    function saveTitles(map) {{
      return hlWriteStore(TITLE_KEY, map, '标题未能保存，请检查浏览器存储权限');
    }}
    function effectiveTitle(art, editsMap, titlesMap) {{
      if (!art) return '';
      const tMap = titlesMap || loadTitles();
      const direct = tMap[art.id];
      if (typeof direct === 'string' && direct.trim()) return direct.trim();
      const map = editsMap || loadEdits();
      const origT = map[editKey(art.id, 'original')]?.title;
      const edT = map[editKey(art.id, 'editorial')]?.title;
      const chosen = (currentArticle && currentArticle.id === art.id)
        ? (map[editKey(art.id, currentStyle)]?.title || origT || edT)
        : (origT || edT);
      return (typeof chosen === 'string' && chosen.trim()) ? chosen.trim() : art.title;
    }}
    function hasCustomTitle(art, editsMap, titlesMap) {{
      if (!art || art.isCustom) return false;
      return effectiveTitle(art, editsMap, titlesMap) !== art.title;
    }}
    function persistArticleTitle(art, rawTitle) {{
      if (!art) return false;
      const clean = String(rawTitle || '').replace(/\\s+/g, ' ').trim() || art.title;
      if (art.isCustom) {{
        if (clean !== art.title) {{
          art.title = clean;
          const customs = loadCustomArticles();
          const hit = customs.find(c => c.id === art.id);
          if (hit) {{
            hit.title = clean;
            hit.searchText = clean + ' ' + (hit.hook || '');
            if (!saveCustomArticles(customs)) return false;
          }}
        }}
        return true;
      }}
      const tMap = loadTitles(true);
      if (!tMap) return false;
      if (clean === art.title) delete tMap[art.id];
      else tMap[art.id] = clean;
      if (!saveTitles(tMap)) return false;
      const edits = loadEdits(true);
      if (edits) {{
        let touched = false;
        for (const mode of ['original', 'editorial']) {{
          const k = editKey(art.id, mode);
          if (isUsableDraft(edits[k])) {{
            const nextT = clean !== art.title ? clean : undefined;
            if (edits[k].title !== nextT) {{
              edits[k].title = nextT;
              touched = true;
            }}
          }}
        }}
        if (touched) {{
          saveEdits(edits);
          if (currentArticle && currentArticle.id === art.id) {{
            storedDraftSnapshot = JSON.stringify(edits[editKey(art.id, currentStyle)] ?? null);
          }}
        }}
      }}
      return true;
    }}
    function currentRev(art, mode) {{
      return mode === 'original' ? art.revOriginal : art.revEditorial;
    }}
    function currentBaseHtml(art, mode) {{
      return mode === 'original' ? art.htmlOriginal : art.htmlEditorial;
    }}

    const articleBlue = '#32436F';
    const articleBlack = '#3E3E3E';
    const blueTitles = '[data-hl-opening-subtitle], [data-hl-sec-title]';

    // Preserve the hue of dark custom swatches but make both permitted inks legible.
    function readablePaper(hex) {{
      const rgb = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
      const linear = rgb.map(v => v <= 10 ? v / 3294.6 : ((v / 255 + .055) / 1.055) ** 2.4);
      const lum = linear[0] * .2126 + linear[1] * .7152 + linear[2] * .0722;
      if (lum >= .45) return hex;
      return '#' + rgb.map(v => Math.round(204 + v * .2).toString(16)).join('');
    }}

    function normalizeArticleInk(root) {{
      // Gentle legacy cleanup only: upgrade legacy harsh #000000 body text in old drafts to Xiumi #3E3E3E,
      // and keep image captions at #8A8A8A. Never overwrite user's chosen text colors.
      root.querySelectorAll('[style], [color], [bgcolor]').forEach(el => {{
        const s = el.style;
        if (el.hasAttribute('color')) {{
          s.color = el.getAttribute('color');
          el.removeAttribute('color');
        }}
        if (el.hasAttribute('bgcolor')) {{
          s.backgroundColor = el.getAttribute('bgcolor');
          el.removeAttribute('bgcolor');
        }}
        if (s.webkitTextFillColor) s.removeProperty('-webkit-text-fill-color');
        const isImgCap = el.matches('[data-hl-cap], [data-hl-cap] *') || !!el.querySelector(':scope > [data-hl-cap]');
        if (isImgCap) {{
          if (!s.color) s.color = '#8A8A8A';
        }}
        if (isOpaqueBg(s.backgroundColor) && el.textContent.trim()) {{
          const hex = rgbToHex(s.backgroundColor);
          const paper = readablePaper(hex);
          if (paper !== hex) s.backgroundColor = paper;
        }}
      }});
    }}


    // Upgrade old user drafts in memory only. Do not reset text, photos or a manually edited heading.
    function mountArticle(root, art, mode, saved) {{
      let html = saved ? saved.html : currentBaseHtml(art, mode);
      if (document.body.classList.contains('phone-preview-mode') && STUDIO.xiumiMirror) {{
        html = html.replace(/<img([^>]*?)src="(https:\\/\\/img\\.xiumi\\.us\\/[^"]+)"/gi, (m, pre, orig) => {{
          const mirror = resolveMirrorUrl(orig);
          return mirror ? `<img${{pre}}data-hl-orig-src="${{orig}}" src="${{mirror}}"` : m;
        }});
      }}
      root.innerHTML = html;
      if (!saved) return;
      const article = root.firstElementChild;
      // An editable host wraps long URLs by default; standalone HTML and most readers do not.
      if (article && !article.style.overflowWrap) article.style.overflowWrap = 'anywhere';
      const gif = article?.firstElementChild;
      // Restore only the original badge in drafts made with the old template selector.
      // Keep the author's own chapter title, including inline formatting.
      const changed = root.querySelectorAll('[data-hl-sec-style]:not([data-hl-sec-style="xiumi_sprite"])');
      if (mode === 'original' && changed.length) {{
        const template = document.createElement('template');
        template.innerHTML = art.htmlOriginal;
        const headers = Array.from(template.content.querySelectorAll('[data-hl-sec]'));
        changed.forEach(el => {{
          const heading = el.querySelector('[data-hl-sec-title]');
          const orig = headers.find(h => h.dataset.hlSec === el.dataset.hlSec)?.cloneNode(true);
          if (!orig || !heading) return;
          orig.querySelector('[data-hl-sec-title]').replaceChildren(...heading.childNodes);
          el.replaceWith(orig);
        }});
      }}
      const ending = firstEnding(article);
      if (ending) ending.setAttribute('data-hl-ending', '1');
      if (art.openingSubtitle && saved.baseRev !== currentRev(art, mode) &&
          !root.querySelector('[data-hl-opening-subtitle]') &&
          gif?.querySelector('img')?.src === STUDIO.assets[0][1]) {{
        const template = document.createElement('template');
        template.innerHTML = currentBaseHtml(art, mode);
        const heading = template.content.querySelector('[data-hl-opening-subtitle]');
        if (heading) gif.after(heading);
      }}
      normalizeArticleInk(root);
    }}

    function loadStatuses(forWrite = false) {{
      return loadStoredMap(STATUS_KEY, forWrite);
    }}
    function saveStatuses(map) {{
      return hlWriteStore(STATUS_KEY, map, '发布状态未保存，请检查浏览器存储权限');
    }}
    function getStatus(art) {{
      const map = loadStatuses();
      return map[art.id] || art.statusDefault || 'todo';
    }}
    function setStatus(id, val) {{
      const map = loadStatuses(true);
      if (!map) return false;
      map[id] = val;
      return saveStatuses(map);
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
        <div class="kpi"><div class="kpi-label">待发布</div><div class="kpi-val">${{todo}}</div><div class="kpi-note">默认列表仅展示待发</div></div>
        <div class="kpi"><div class="kpi-label">已发布</div><div class="kpi-val">${{done}}</div><div class="kpi-note">发过即隐藏，仅已发布可见</div></div>
        <div class="kpi"><div class="kpi-label">原版实测基准</div><div class="kpi-val">${{STUDIO.originalAuditedCount}} 篇</div><div class="kpi-note">字号 16 / 行高 2 / 字距 0.5</div></div>
      `;
    }}

    function getDynamicFilters() {{
      const baseCats = ['三大点', '四大点', '五大点'];
      const extraCats = [];
      for (const a of STUDIO.articles) {{
        const c = (a.category || '').trim();
        if (c && c !== '待发布' && c !== '已发布' && !baseCats.includes(c) && !extraCats.includes(c)) {{
          extraCats.push(c);
        }}
      }}
      return ['待发布', ...baseCats, ...extraCats, '已发布'];
    }}

    function renderPills() {{
      const arts = STUDIO.articles;
      const pills = getDynamicFilters();
      if (!pills.includes(activeFilter)) activeFilter = '待发布';
      const countFor = (f) => {{
        if (f === '待发布') return arts.filter(a => getStatus(a) !== 'done').length;
        if (f === '已发布') return arts.filter(a => getStatus(a) === 'done').length;
        return arts.filter(a => a.category === f && getStatus(a) !== 'done').length;
      }};
      document.getElementById('filter-pills').innerHTML = pills.map(f =>
        `<button class="pill ${{activeFilter === f ? 'active' : ''}}" onclick="setFilter('${{escapeHtml(f)}}')">${{escapeHtml(f)}} <span style="opacity:0.75;font-weight:600;">${{countFor(f)}}</span></button>`
      ).join('');
    }}

    function setFilter(f) {{
      activeFilter = f;
      renderPills();
      renderGrid();
    }}

    function getFiltered() {{
      const q = searchQuery.trim().toLowerCase();
      const edits = q ? loadEdits() : null;
      const titles = q ? loadTitles() : null;
      return STUDIO.articles.filter(a => {{
        const st = getStatus(a);
        if (activeFilter === '已发布') {{
          if (st !== 'done') return false;
        }} else {{
          if (st === 'done') return false;
          if (activeFilter !== '待发布' && a.category !== activeFilter) return false;
        }}
        if (q) {{
          const t = effectiveTitle(a, edits, titles).toLowerCase();
          if (!((a.searchText || '').toLowerCase().includes(q) || t.includes(q))) return false;
        }}
        return true;
      }});
    }}

    // Match quickCopyRich: an original draft wins; otherwise use the editorial draft.
    // Use an inert document to avoid fetching images just to count a saved draft.
    const draftWordCache = new Map();
    const gridCoverSnapshots = new Map();
    let pendingGridSnapshot = null;
    function coverSnapshot(id, map) {{
      const orig = editKey(id, 'original');
      const editorial = editKey(id, 'editorial');
      const mode = !isUsableDraft(map[orig]) && isUsableDraft(map[editorial]) ? 'editorial' : 'original';
      const key = editKey(id, mode);
      return {{ mode, key, version: JSON.stringify(map[key] ?? null) }};
    }}
    function gridWordCount(a, edits) {{
      const orig = edits[editKey(a.id, 'original')];
      const saved = orig || edits[editKey(a.id, 'editorial')];
      if (!saved) {{
        draftWordCache.delete(a.id);
        return a.wordCount;
      }}
      const mode = orig ? 'original' : 'editorial';
      const cached = draftWordCache.get(a.id);
      if (cached && cached.mode === mode && cached.rev === saved.baseRev && cached.html === saved.html) return cached.total;
      const doc = document.createElement('template').content.ownerDocument;
      const root = doc.createElement('div');
      mountArticle(root, a, mode, saved);
      const total = computeBodyWordStats(root).total;
      draftWordCache.set(a.id, {{ mode, rev: saved.baseRev, html: saved.html, total }});
      return total;
    }}

    function renderGrid() {{
      const wordEdits = loadEdits();
      const titleMap = loadTitles();
      gridCoverSnapshots.clear();
      const list = getFiltered();
      const grid = document.getElementById('card-grid');
      const slot = `
        <div class="add-slot" onclick="createNewCustomArticle()" role="button" tabindex="0" title="点击新建一篇带海荔原版头尾与角标的空白图文">
          <div style="width:42px;height:42px;border-radius:50%;background:#1E2E4F;color:#FDF0D8;font-size:24px;line-height:42px;font-weight:700;margin-bottom:10px;">＋</div>
          <strong>＋ 新建一篇海荔图文</strong>
          <p>自带原版开头动图、01–05 海荔角标与结尾 10 张 Offer 轮播，点此一键新建并自由写稿、拖图、贴秀米块。</p>
        </div>
      `;
      if (!list.length) {{
        const q = searchQuery.trim().toLowerCase();
        if (activeFilter === '已发布' && !q) {{
          grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">暂无已发布图文；在待发文章卡片上点「标已发」后会自动归档到这里，并从待发与分类列表中隐藏。</div>`;
          return;
        }}
        if (q && activeFilter !== '已发布') {{
          const doneHits = STUDIO.articles.filter(a => {{
            if (getStatus(a) !== 'done') return false;
            const t = effectiveTitle(a, wordEdits, titleMap).toLowerCase();
            return (a.searchText || '').toLowerCase().includes(q) || t.includes(q);
          }}).length;
          const hint = doneHits > 0 ? `（在「已发布」归档中有 ${{doneHits}} 篇匹配，点上方「已发布」可查看）` : '';
          grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">当前待发列表中没有匹配的文章${{hint}}。</div>`;
          return;
        }}
        if (activeFilter === '待发布' && !q) {{
          grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">当前待发图文已全部发布完毕（已发文章已自动归档至上方「已发布」标签）。</div>` + slot;
          return;
        }}
        grid.innerHTML = `<div class="empty-state" style="grid-column:1/-1;">没有匹配当前筛选条件的待发文章。</div>`;
        return;
      }}
      const cards = list.map(a => {{
        gridCoverSnapshots.set(a.id, coverSnapshot(a.id, wordEdits));
        const st = getStatus(a);
        const stLabel = st === 'done' ? '已发布' : '待发布';
        const stCls = st === 'done' ? 'tag-done' : 'tag-todo';
        const orig = wordEdits[editKey(a.id, 'original')];
        const saved = orig || wordEdits[editKey(a.id, 'editorial')];
        const coverSrc = saved?.coverUrl || a.cover;
        const imgCnt = saved?.imgCount ?? a.bodyImages;
        const theme = saved && !orig ? {{name: '海荔期刊体', primary: '#32436F'}} : saved?.theme;
        const tColor = theme?.primary || a.themePrimary || '#32436F';
        const tName = theme?.name || a.themeName || '海荔经典蓝';
        const dispTitle = effectiveTitle(a, wordEdits, titleMap);
        const customized = !!saved || hasCustomTitle(a, wordEdits, titleMap);
        return `
          <article class="card" data-action="open" data-id="${{escapeHtml(a.id)}}">
            <div class="thumb-wrap">
              <img src="${{escapeHtml(coverSrc)}}" alt="" loading="lazy" />
              <div class="thumb-badges">
                <span class="tag tag-cat" style="background:${{escapeHtml(tColor)}};">${{escapeHtml(a.category)}}</span>
                <span class="tag ${{stCls}}">${{stLabel}}</span>
              </div>
              <button class="cover-swap-btn" data-action="swap-cover" data-id="${{escapeHtml(a.id)}}" title="直接替换本篇封面/首张配图">📷 换配图</button>
            </div>
            <div class="card-body">
              <div class="card-meta">
                <span>${{escapeHtml(a.date)}} · <span class="theme-pill-tag"><span class="th-dot" style="background:${{escapeHtml(tColor)}};"></span>${{escapeHtml(tName)}}</span>${{a.isCustom ? ` · <strong style="color:#246347">自建稿</strong>` : (customized ? ` · <strong style="color:var(--gold-dark)">已自定义</strong>` : '')}}</span>
                <span class="word-pill">共 ${{gridWordCount(a, wordEdits)}} 字 · ${{imgCnt}} 图</span>
              </div>
              <h2 class="card-title">${{escapeHtml(dispTitle)}}</h2>
              <p class="card-hook">${{escapeHtml(a.hook)}}</p>
              <div class="card-foot">
                <span class="card-link">查看全文 / 换色换图 →</span>
                <div class="card-actions">
                  ${{a.isCustom ? `<button class="mini-btn" style="color:#A63228;" data-action="delete-custom" data-id="${{escapeHtml(a.id)}}" title="删除这篇新建草稿">删除</button>` : ''}}
                  <button class="mini-btn" data-action="edit-title" data-id="${{escapeHtml(a.id)}}" title="直接修改本篇主标题">改标题</button>
                  <button class="mini-btn" data-action="toggle-status" data-id="${{escapeHtml(a.id)}}">${{st === 'done' ? '改待发' : '标已发'}}</button>
                  <button class="mini-btn primary" data-action="copy-rich" data-id="${{escapeHtml(a.id)}}">复制正文</button>
                </div>
              </div>
            </div>
          </article>
        `;
      }}).join('');
      grid.innerHTML = cards + (activeFilter !== '已发布' && !searchQuery.trim() ? slot : '');
    }}

    function quickToggleStatus(id) {{
      const art = STUDIO.articles.find(x => x.id === id);
      if (!art) return;
      const next = getStatus(art) === 'done' ? 'todo' : 'done';
      if (!setStatus(id, next)) return;
      renderKpis();
      renderPills();
      renderGrid();
      showToast(next === 'done' ? '已移入「已发布」（当前列表已隐藏，点上方「已发布」可查看）' : '已移回「待发布」列表');
    }}

    async function copyHtmlPayload(htmlStr, plainStr) {{
      try {{
        const htmlBlob = new Blob([htmlStr], {{ type: 'text/html' }});
        const textBlob = new Blob([plainStr], {{ type: 'text/plain' }});
        await navigator.clipboard.write([new ClipboardItem({{ 'text/html': htmlBlob, 'text/plain': textBlob }})]);
        showToast('富文本已复制，可直接粘进公众号后台');
        return true;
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
        try {{
          if (!document.execCommand('copy')) throw new Error();
          showToast('已用兼容模式复制富文本');
          return true;
        }} catch (_) {{
          showToast('复制失败，请检查剪贴板权限或下载单篇');
          return false;
        }} finally {{
          sel.removeAllRanges();
          tmp.remove();
        }}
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
        try {{
          if (!document.execCommand('copy')) throw new Error();
          showToast(msg);
        }} catch (_) {{
          showToast('复制失败，请检查剪贴板权限');
        }} finally {{
          ta.remove();
        }}
      }}
    }}

    function quickCopyRich(id) {{
      const art = STUDIO.articles.find(x => x.id === id);
      if (!art) return;
      const savedOrig = getSavedEdit(art, 'original');
      const savedEd = getSavedEdit(art, 'editorial');
      const useEditorial = !savedOrig && savedEd;
      const note = useEditorial ? '（已复制你手改的期刊体版本）' : '';
      const tmp = document.createElement('div');
      mountArticle(tmp, art, useEditorial ? 'editorial' : 'original', savedOrig || savedEd);
      applyDynamicTime(tmp, getActivePublishDate());
      unwrapDynamicTime(tmp);
      // Detached innerText is textContent: it loses <br> and adds template whitespace.
      tmp.style.cssText = 'position:fixed;left:-9999px;top:0;width:390px;pointer-events:none';
      tmp.inert = true;
      document.body.appendChild(tmp);
      let plain;
      try {{ plain = tmp.innerText; }} finally {{ tmp.remove(); }}
      copyHtmlPayload(tmp.innerHTML, plain).then(ok => {{
        if (ok && note) showToast('富文本已复制 ' + note);
      }});
    }}

    function openDetail(id) {{
      const art = STUDIO.articles.find(x => x.id === id);
      if (!art) return;
      if (currentArticle && !canLeaveDraft()) return;
      currentArticle = art;
      window.__hlUnlockAll = false;
      syncUnlockUi();
      const edits = loadEdits();
      currentStyle = edits[editKey(id, 'original')] ? 'original'
        : edits[editKey(id, 'editorial')] || (art.isCustom && art.defaultStyle === 'editorial')
          ? 'editorial' : 'original';
      document.getElementById('detail-content').setAttribute('contenteditable', 'false');
      const isPhonePrev = document.body.classList.contains('phone-preview-mode');
      document.getElementById('detail-title').setAttribute('contenteditable', isPhonePrev ? 'false' : 'true');
      document.getElementById('detail-edit-btn').textContent = '开启直接编辑';
      document.getElementById('detail-edit-btn').classList.remove('btn-gold', 'editing-on');
      document.getElementById('fmt-bar').classList.remove('open');
      renderDetail();
      document.getElementById('detail-overlay').classList.add('open');
      document.body.style.overflow = 'hidden';
      document.getElementById('detail-overlay').scrollTop = 0;
      syncFmtBarTop();
    }}

    function closeDetail() {{
      if (!canLeaveDraft()) return;
      ++photoRequest;
      hideImgActionBar();
      hideBlockInsertBar();
      window.__hlUnlockAll = false;
      syncUnlockUi();
      document.getElementById('detail-title').setAttribute('contenteditable', 'false');
      lastRange = null;
      fmtHistory = [];
      fmtHistIdx = -1;
      savedSnapshot = '';
      uneditedSnapshot = null;
      storedDraftSnapshot = 'null';
      document.getElementById('fmt-bar').classList.remove('open');
      document.getElementById('detail-overlay').classList.remove('open');
      document.body.style.overflow = '';
      currentArticle = null;
      renderKpis();
      renderPills();
      renderGrid();
    }}

{article_builder.WORD_STATS_JS}
{article_builder.DYNAMIC_TIME_JS}
    let activePublishDateStr = '';
    function getActivePublishDate() {{
      return parseIsoDay(activePublishDateStr) || new Date();
    }}
    function updateStaleBanner(art, refDate) {{
      const box = document.getElementById('stale-banner');
      const txt = document.getElementById('stale-banner-text');
      if (!box || !txt) return;
      if (art && art.staleAfter) {{
        const cut = parseIsoDay(art.staleAfter);
        const ref = new Date(refDate.getFullYear(), refDate.getMonth(), refDate.getDate());
        if (cut && ref > cut) {{
          txt.textContent = '⚠ 时效提醒：' + (art.staleNote || `本文数据基准截至 ${{art.staleAfter}}，发布前请核对最新官方公告。`);
          box.style.display = 'flex';
          return;
        }}
      }}
      box.style.display = 'none';
    }}
    function syncDynamicTimeUI(notify = false) {{
      const refDate = getActivePublishDate();
      const inp = document.getElementById('pub-date-input');
      const rst = document.getElementById('pub-date-reset');
      const iso = formatIsoDay(refDate);
      if (inp && inp.value !== iso) inp.value = iso;
      if (rst) rst.hidden = !activePublishDateStr;
      const root = document.getElementById('detail-content');
      const changed = applyDynamicTime(root, refDate);
      updateStaleBanner(currentArticle, refDate);
      refreshLiveWordCount();
      if (notify) {{
        showToast(changed ? `已按 ${{iso}} 实时校准时间表述（更新 ${{changed}} 处）` : `已切换拟发日期为 ${{iso}}（本篇无相对时间词）`);
      }}
    }}
    function onPublishDateChange(val) {{
      const todayIso = formatIsoDay(new Date());
      activePublishDateStr = val && val !== todayIso ? val : '';
      syncDynamicTimeUI(true);
    }}
    function resetPublishDate() {{
      activePublishDateStr = '';
      syncDynamicTimeUI(true);
    }}
    function refreshLiveWordCount() {{
      const root = document.getElementById('detail-content');
      if (!root || !currentArticle) return;
      const st = computeBodyWordStats(root);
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

    let activeHoverImg = null;
    let pendingImgTarget = null;
    let pendingImgMode = 'replace'; // 'replace' | 'insertAfter' | 'append' | 'gridCover'
    let pendingGridArtId = null;
    let selectedCardEl = null;
    let activeGalCat = '全部';
    let currentThemeObj = null;

    function getReplaceableImages(root) {{
      if (!root) return [];
      const marked = Array.from(root.querySelectorAll('img[data-hl-img="1"]'));
      if (marked.length) return marked.filter(im => !im.closest('[data-hl-fixed], [data-hl-ui-locked]'));
      return Array.from(root.querySelectorAll('img')).filter(im => {{
        if (im.closest('[data-hl-fixed], [data-hl-ui-locked]')) return false;
        if (im.closest('svg')) return false;
        const s = im.getAttribute('src') || '';
        if (s.includes('img.xiumi.us/xmi/ua/3alkz/i/')) return false;
        return true;
      }});
    }}

    function getActionableImages(root) {{
      if (!root) return [];
      if (window.__hlUnlockAll) {{
        return Array.from(root.querySelectorAll('img')).filter(im => !im.closest('svg'));
      }}
      return getReplaceableImages(root);
    }}

    function firstEnding(article) {{
      if (!article) return null;
      const marker = article.querySelector(':scope > [data-hl-ending]');
      if (marker) return marker;
      // Older drafts have no marker. The arrows occur AFTER the carousel.
      const header = Array.from(article.children).find(el => el.querySelector('img')?.src === STUDIO.offerHeader);
      const bridge = header?.previousElementSibling;
      return bridge?.textContent.trim() === '{article_builder.LEGACY_BRIDGE}' ? bridge : header;
    }}

    function lockFixedBlocks(root) {{
      if (!root) return;
      if (window.__hlUnlockAll) {{
        root.querySelectorAll('[data-hl-ui-locked]').forEach(el => {{
          el.removeAttribute('contenteditable');
          el.removeAttribute('data-hl-ui-locked');
        }});
        return;
      }}
      const lock = el => {{
        if (!el) return;
        el.setAttribute('contenteditable', 'false');
        el.setAttribute('data-hl-ui-locked', '1');
      }};
      const article = root.firstElementChild;
      if (!article) return;
      for (let el = firstEnding(article); el; el = el.nextElementSibling) lock(el);
      // Only the image block is fixed; the subtitle and chapter text stay editable.
      article.querySelectorAll('img[data-hl-fixed]').forEach(im => {{
        if (!im.closest('[data-hl-ui-locked]')) lock(im.parentElement?.parentElement);
      }});
    }}
    function crossesFixedBlock(range) {{
      if (window.__hlUnlockAll) return false;
      return range && Array.from(detailContentEl.querySelectorAll('[data-hl-ui-locked]'))
        .some(el => range.intersectsNode(el));
    }}
    function syncUnlockUi() {{
      const btn = document.getElementById('btn-unlock-all');
      const hint = document.getElementById('badge-lock-hint');
      const unlocked = !!window.__hlUnlockAll;
      if (btn) {{
        btn.textContent = unlocked ? '🔓 全篇已解锁' : '🔒 头尾保护';
        btn.classList.toggle('unlocked-on', unlocked);
      }}
      if (hint) {{
        hint.textContent = unlocked
          ? '已开启全篇解锁 · 片头动图、01–05角标、Offer轮播与名片均可修改替换'
          : '章节角标 01–05 · 海荔原版已锁定';
      }}
    }}
    function toggleUnlockAll() {{
      ensureEditActive();
      window.__hlUnlockAll = !window.__hlUnlockAll;
      syncUnlockUi();
      lockFixedBlocks(detailContentEl);
      hideBlockInsertBar();
      hideImgActionBar();
      showToast(window.__hlUnlockAll
        ? '已解锁全篇头尾：现在可点击修改片头动图、01–05角标、10张Offer轮播图及底部名片文字'
        : '已恢复头尾保护：片头动图、01–05角标与结尾8件套防误删已开启');
    }}

    function resolveMirrorUrl(origUrl) {{
      const map = STUDIO.xiumiMirror || {{}};
      const rel = map[origUrl];
      if (!rel) return '';
      if (window.location.protocol === 'http:' || window.location.protocol === 'https:') {{
        return new URL(rel, window.location.href).href;
      }}
      return LIVE_STUDIO_BASE + rel;
    }}

    function updateRetryImgBtn() {{
      const btn = document.getElementById('pp-retry-img-btn');
      if (!btn) return;
      const imgs = Array.from(detailContentEl.querySelectorAll('img'));
      const hasFailed = imgs.some(im => im.dataset.hlImgFailed === '1');
      btn.style.display = (document.body.classList.contains('phone-preview-mode') && hasFailed) ? 'inline-block' : 'none';
    }}

    function ensureMobileSafeImages(root) {{
      const preferMirror = document.body.classList.contains('phone-preview-mode');
      const imgs = Array.from(root.querySelectorAll('img'));
      imgs.forEach(im => {{
        im.setAttribute('referrerpolicy', 'no-referrer');
        const orig = im.getAttribute('data-hl-orig-src') || im.getAttribute('src') || '';
        const mirror = resolveMirrorUrl(orig);
        if (preferMirror && mirror && im.getAttribute('src') !== mirror) {{
          im.setAttribute('data-hl-orig-src', orig);
          im.setAttribute('src', mirror);
        }}
        im.onload = () => {{
          delete im.dataset.hlImgFailed;
          updateRetryImgBtn();
        }};
        im.onerror = () => {{
          const tried = Number(im.dataset.hlRetry || '0');
          if (mirror && im.getAttribute('src') !== mirror) {{
            im.setAttribute('data-hl-orig-src', orig);
            im.dataset.hlRetry = String(tried + 1);
            im.setAttribute('src', mirror);
            return;
          }}
          if (tried < 2) {{
            im.dataset.hlRetry = String(tried + 1);
            const cur = im.getAttribute('src') || orig;
            const sep = cur.includes('?') ? '&' : '?';
            setTimeout(() => {{ im.setAttribute('src', cur.replace(/[?&]_r=\\d+/g, '') + sep + '_r=' + Date.now()); }}, 600);
            return;
          }}
          im.dataset.hlImgFailed = '1';
          updateRetryImgBtn();
        }};
      }});
      updateRetryImgBtn();
    }}

    function retryBrokenPreviewImages() {{
      const imgs = Array.from(detailContentEl.querySelectorAll('img'));
      let count = 0;
      imgs.forEach(im => {{
        if (!im.complete || im.naturalWidth === 0 || im.dataset.hlImgFailed === '1') {{
          count++;
          delete im.dataset.hlImgFailed;
          im.dataset.hlRetry = '0';
          const orig = im.getAttribute('data-hl-orig-src') || im.getAttribute('src') || '';
          const mirror = resolveMirrorUrl(orig);
          const target = mirror || orig;
          const sep = target.includes('?') ? '&' : '?';
          im.setAttribute('src', target.replace(/[?&]_r=\\d+/g, '') + sep + '_r=' + Date.now());
        }}
      }});
      updateRetryImgBtn();
      showToast(count ? `正在重试 ${{count}} 张图片...` : '所有图片均已正常显示');
    }}

    function getCleanDetailHtml(opts = {{}}) {{
      const unwrapTime = !!opts.unwrapTime;
      const el = document.getElementById('detail-content');
      const inertDoc = document.implementation.createHTMLDocument('');
      const clone = inertDoc.importNode(el, true);
      clone.querySelectorAll('img[data-hl-orig-src]').forEach(im => {{
        const orig = im.getAttribute('data-hl-orig-src');
        if (orig) im.setAttribute('src', orig);
        im.removeAttribute('data-hl-orig-src');
      }});
      clone.querySelectorAll('img').forEach(im => {{
        im.removeAttribute('data-hl-retry');
        im.removeAttribute('data-hl-img-failed');
      }});
      clone.querySelectorAll('[data-hl-ui-locked]').forEach(el => {{
        el.removeAttribute('contenteditable');
        el.removeAttribute('data-hl-ui-locked');
      }});
      applyDynamicTime(clone, getActivePublishDate());
      if (unwrapTime) unwrapDynamicTime(clone);
      // Keep caption color intact without overwriting user's manual text colors.
      clone.querySelectorAll('[data-hl-cap]').forEach(cap => {{
        if (!cap.style.color) cap.style.color = '#8A8A8A';
      }});
      clone.querySelectorAll('.hl-img-hover, .hl-img-drop-target, .hl-card-selected, .hl-blk-active, [class=""]').forEach(n => {{
        n.classList.remove('hl-img-hover', 'hl-img-drop-target', 'hl-card-selected', 'hl-blk-active');
        if (!n.classList.length) n.removeAttribute('class');
      }});
      return clone.innerHTML;
    }}

    function togglePalette() {{
      const button = document.getElementById('toggle-palette');
      const expanded = button.getAttribute('aria-expanded') !== 'true';
      button.setAttribute('aria-expanded', String(expanded));
      button.textContent = (expanded ? '收起配色' : '展开配色') + ' · 整篇主题和卡片底色';
    }}

    function renderThemeAndCardControls() {{
      const tw = document.getElementById('theme-chips-wrap');
      const rootSec = document.querySelector('#detail-content > section');
      const curTid = (rootSec && rootSec.getAttribute('data-hl-theme')) || (currentArticle && currentArticle.theme) || 'navy';
      const customColor = rootSec?.getAttribute('data-hl-custom-color');
      currentThemeObj = (curTid === 'custom' && customColor ? customTheme(customColor) : STUDIO.themes[curTid]) || STUDIO.themes.navy;
      document.getElementById('custom-theme-pick').value = currentThemeObj.primary;
      if (tw) {{
        tw.innerHTML = Object.entries(STUDIO.themes).map(([tid, t]) =>
          `<button class="th-chip ${{tid === curTid ? 'active' : ''}}" onclick="applyArticleTheme('${{tid}}')" title="${{escapeHtml(t.name)}}"><span class="th-dot" style="background:${{t.primary}};"></span>${{escapeHtml(t.name)}}</button>`
        ).join('');
      }}
      const cw = document.getElementById('card-tones-wrap');
      if (cw) {{
        cw.innerHTML = Object.entries(STUDIO.cardTones).map(([k, tn]) =>
          `<button class="card-swatch" style="background:${{tn.bg}};color:#32436F;border-color:${{tn.border}};" onclick="applyCardTone('${{k}}')" title="${{escapeHtml(tn.name)}}">${{escapeHtml(tn.name.replace(/底|羊皮纸|金边|杂志/g, ''))}}</button>`
        ).join('');
      }}
      const infoTh = document.getElementById('info-theme');
      if (infoTh && currentThemeObj) infoTh.textContent = currentStyle === 'editorial' ? '海荔期刊体' : currentThemeObj.name;
    }}

    function refreshSideImageList() {{
      const root = document.getElementById('detail-content');
      const listEl = document.getElementById('side-img-list');
      if (!root || !listEl || !currentArticle) return;
      const imgs = getReplaceableImages(root);
      document.getElementById('info-imgs').textContent = imgs.length + ' 张（正文配图，可换）';
      if (!imgs.length) {{
        listEl.innerHTML = `<div style="font-size:12px;color:#888;padding:4px 0;">当前无正文配图，可点下方新增</div>`;
        return;
      }}
      listEl.innerHTML = imgs.map((im, idx) => `
        <div class="side-img-item">
          <img src="${{escapeHtml(im.src)}}" alt="" onclick="scrollToBodyImg(${{idx}})" style="cursor:pointer;" title="点击定位到此图" />
          <div style="flex:1;min-width:0;">
            <div style="font-size:11.5px;font-weight:700;color:var(--navy);margin-bottom:3px;">配图 ${{idx + 1}} ${{idx === 0 ? '（兼封面）' : ''}}</div>
            <div style="display:flex;gap:4px;flex-wrap:wrap;">
              <button class="mini-btn primary" style="padding:3px 4px;font-size:11px;" onclick="sidePickLocal(${{idx}})">换本地</button>
              <button class="mini-btn" style="padding:3px 4px;font-size:11px;" onclick="sideOpenGal(${{idx}})">选图库</button>
              <button class="mini-btn" style="padding:3px 4px;font-size:11px;" onclick="sidePasteUrl(${{idx}})">链接</button>
            </div>
          </div>
        </div>
      `).join('');
    }}

    function scrollToBodyImg(idx) {{
      const imgs = getReplaceableImages(document.getElementById('detail-content'));
      if (imgs[idx]) {{
        imgs[idx].scrollIntoView({{ behavior: 'smooth', block: 'center' }});
        showImgActionBar(imgs[idx]);
      }}
    }}
    function sidePickLocal(idx) {{
      const imgs = getReplaceableImages(document.getElementById('detail-content'));
      if (!imgs[idx]) return;
      pendingImgTarget = imgs[idx];
      pendingImgMode = 'replace';
      document.getElementById('img-file-input').click();
    }}
    function sideOpenGal(idx) {{
      const imgs = getReplaceableImages(document.getElementById('detail-content'));
      if (!imgs[idx]) return;
      openGalleryModal(imgs[idx], 'replace');
    }}
    function sidePasteUrl(idx) {{
      const imgs = getReplaceableImages(document.getElementById('detail-content'));
      if (!imgs[idx]) return;
      imgBarPasteUrl(imgs[idx]);
    }}
    function triggerAddNewImage(kind) {{
      const imgs = getReplaceableImages(document.getElementById('detail-content'));
      const lastWrap = imgs.length ? (imgs[imgs.length - 1].closest('[data-hl-img-wrap]') || imgs[imgs.length - 1].parentElement) : null;
      if (kind === 'local') {{
        pendingImgTarget = lastWrap;
        pendingImgMode = lastWrap ? 'insertAfter' : 'append';
        document.getElementById('img-file-input').click();
      }} else {{
        openGalleryModal(lastWrap, lastWrap ? 'insertAfter' : 'append');
      }}
    }}

    function renderDetail() {{
      if (!currentArticle) return;
      cancelPendingSave();
      hideImgActionBar();
      hideBlockInsertBar();
      selectedCardEl = null;
      const frame = document.getElementById('phone-frame');
      frame.classList.toggle('desktop', currentViewport === 'desktop');
      frame.classList.toggle('editorial-pad', currentStyle === 'editorial');
      document.getElementById('theme-strip').style.display = currentStyle === 'original' ? 'block' : 'none';

      document.getElementById('style-orig-btn').classList.toggle('active', currentStyle === 'original');
      document.getElementById('style-ed-btn').classList.toggle('active', currentStyle === 'editorial');
      document.getElementById('vp-mobile-btn').classList.toggle('active', currentViewport === 'mobile');
      document.getElementById('vp-desktop-btn').classList.toggle('active', currentViewport === 'desktop');

      const saved = getSavedEdit(currentArticle, currentStyle);
      // Compare the actual stored entry, not the normalized DOM of a migrated draft.
      storedDraftSnapshot = JSON.stringify(saved);
      const rev = currentRev(currentArticle, currentStyle);

      const titleEl = document.getElementById('detail-title');
      const isPhonePrev = document.body.classList.contains('phone-preview-mode');
      titleEl.textContent = effectiveTitle(currentArticle);
      titleEl.setAttribute('contenteditable', isPhonePrev ? 'false' : 'true');
      titleEl.title = '直接单击即可修改文章主标题（回车完成，自动保存）';
      const titleCustomized = hasCustomTitle(currentArticle);
      document.getElementById('detail-sub').textContent =
        `海荔留学 · ${{currentStyle === 'original' ? '多色差异版式（点正文配图可换图 · 点卡片可换底色）' : '海荔期刊体（固定规范）'}}${{(saved || titleCustomized) ? ' · 已加载你的本地修改' : ''}} · 复制时不含本标题栏`;
      mountArticle(detailContentEl, currentArticle, currentStyle, saved);
      repairChapterMarkers(detailContentEl);
      applyDynamicTime(detailContentEl, getActivePublishDate());
      lockFixedBlocks(detailContentEl);
      ensureMobileSafeImages(detailContentEl);
      // Start from the normalized mounted DOM, not the older serialized HTML.
      savedSnapshot = getCleanDetailHtml();
      uneditedSnapshot = saved ? null : savedSnapshot;
      resetFmtHistory(savedSnapshot);
      setCompactFmt(false);
      updateDraftStatus(false);
      document.getElementById('detail-reset-btn').style.display = (saved || titleCustomized) ? 'inline-block' : 'none';
      const banner = document.getElementById('sync-banner');
      banner.style.display = (saved && saved.baseRev !== rev) ? 'flex' : 'none';
      syncDynamicTimeUI(false);

      document.getElementById('info-date').textContent = currentArticle.date;
      document.getElementById('info-cat').textContent = currentArticle.category;
      const st = getStatus(currentArticle);
      document.getElementById('info-status').textContent = st === 'done' ? '已发布' : '待发布';
      document.getElementById('side-toggle-status').textContent = st === 'done' ? '改回待发布' : '标记为已发布';
      const lbl = document.getElementById('card-tone-label');
      if (lbl) lbl.textContent = '卡片换底色（先点正文某张卡片，或一键混搭）：';
      renderThemeAndCardControls();
      refreshSideImageList();
      refreshLiveWordCount();
    }}

    function setStyleMode(mode) {{
      if (mode === currentStyle || !canLeaveDraft()) return;
      ++photoRequest;
      currentStyle = mode;
      document.getElementById('detail-content').setAttribute('contenteditable', 'false');
      const isPhonePrev = document.body.classList.contains('phone-preview-mode');
      document.getElementById('detail-title').setAttribute('contenteditable', isPhonePrev ? 'false' : 'true');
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
      const titleEl = document.getElementById('detail-title');
      const btn = document.getElementById('detail-edit-btn');
      const fmtBar = document.getElementById('fmt-bar');
      const editing = el.getAttribute('contenteditable') === 'true';
      if (editing && !persistCurrentEdit()) return;
      el.setAttribute('contenteditable', editing ? 'false' : 'true');
      const isPhonePrev = document.body.classList.contains('phone-preview-mode');
      if (titleEl) titleEl.setAttribute('contenteditable', isPhonePrev ? 'false' : 'true');
      btn.textContent = editing ? '开启直接编辑' : '完成编辑（自动保存）';
      btn.classList.toggle('editing-on', !editing);
      fmtBar.classList.toggle('open', !editing);
      if (editing) {{
        setCompactFmt(false);
        hideBlockInsertBar();
      }}
      if (!editing) {{
        syncFmtBarTop();
        try {{ document.execCommand('styleWithCSS', false, true); }} catch (e) {{}}
        syncFmtInspector();
      }}
      showToast(editing ? '已完成编辑' : '编辑已开启：主标题与正文均可直接点击修改，Cmd+Z 可撤销');
    }}

    function cancelPendingSave() {{
      clearTimeout(saveTimer);
      saveTimer = null;
    }}

    function updateDraftStatus(failed, message = '', conflict = false) {{
      saveFailed = failed;
      draftConflict = conflict;
      document.getElementById('save-warning').hidden = !failed;
      if (failed) {{
        document.getElementById('save-warning-text').textContent = conflict
          ? '其他标签页已修改或还原这份草稿，已阻止覆盖。请下载当前稿备份，再返回列表重新打开最新稿。'
          : '修改尚未保存到本机。请下载当前稿备份，或释放浏览器存储空间后重试。';
        document.getElementById('save-retry').hidden = conflict;
        document.getElementById('save-conflict-back').hidden = !conflict;
      }}
      const sub = document.getElementById('detail-sub');
      sub.textContent = sub.textContent.replace(/ · (已自动保存本地修改|修改未保存|正在保存)/g, '');
      if (message) sub.textContent += ' · ' + message;
    }}

    function canLeaveDraft() {{
      return persistCurrentEdit() || window.confirm(draftConflict
        ? '其他标签页已更新这份草稿。取消可下载当前稿备份；确定将放弃当前页未保存的修改，不影响其他标签页的版本。'
        : '本次修改未能保存。取消可继续编辑或下载备份；确定将放弃未保存的修改。');
    }}

    function hasDraftConflict(map, key) {{
      if (key in map && !isUsableDraft(map[key])) {{
        updateDraftStatus(true, '修改未保存');
        document.getElementById('save-warning-text').textContent = '这份本地草稿已损坏，原记录未覆盖。请下载当前稿备份。';
        showToast('本地草稿异常，已保留原记录，请下载当前稿备份');
        return true;
      }}
      if (JSON.stringify(map[key] ?? null) === storedDraftSnapshot) return false;
      updateDraftStatus(true, '修改未保存', true);
      showToast('其他标签页已更新这份草稿。请下载备份，再返回列表重开。');
      return true;
    }}

    function flushPendingSave() {{
      if (!currentArticle) return;
      const titleEl = document.getElementById('detail-title');
      const liveTitle = (titleEl?.textContent || '').replace(/\\s+/g, ' ').trim();
      const titleDirty = !!liveTitle && liveTitle !== effectiveTitle(currentArticle);
      if (saveTimer !== null || titleDirty || document.getElementById('detail-content').getAttribute('contenteditable') === 'true') {{
        persistCurrentEdit();
      }}
    }}

    function persistCurrentEdit() {{
      cancelPendingSave();
      if (!currentArticle) return true;
      const root = document.getElementById('detail-content');
      const titleEl = document.getElementById('detail-title');
      const rawTitleText = (titleEl?.textContent || '').replace(/\\s+/g, ' ').trim();
      const prevEffTitle = effectiveTitle(currentArticle);
      // While the user has cleared #detail-title mid-typing (activeElement === titleEl), don't snap back to default.
      const liveTitle = rawTitleText || (document.activeElement === titleEl ? prevEffTitle : currentArticle.title);
      const titleChanged = liveTitle !== prevEffTitle;
      if (titleChanged) {{
        if (!persistArticleTitle(currentArticle, liveTitle)) {{
          updateDraftStatus(true, '修改未保存');
          return false;
        }}
      }}
      const html = getCleanDetailHtml();
      pushFmtHistory(html);
      const map = loadEdits(true);
      const key = editKey(currentArticle.id, currentStyle);
      const titleCustomNow = hasCustomTitle(currentArticle);
      if (html === savedSnapshot) {{
        if (titleChanged) {{
          const hasSavedBody = !!(map && isUsableDraft(map[key]));
          updateDraftStatus(false, (hasSavedBody || titleCustomNow || currentArticle.isCustom) ? '已自动保存本地修改' : '');
          document.getElementById('detail-reset-btn').style.display = (hasSavedBody || titleCustomNow) ? 'inline-block' : 'none';
        }} else if (saveFailed || document.getElementById('detail-sub').textContent.includes('正在保存')) {{
          updateDraftStatus(false);
        }}
        return true;
      }}
      const imgs = getReplaceableImages(root);
      if (map && hasDraftConflict(map, key)) return false;
      const backToBaseBody = !currentArticle.isCustom && html === uneditedSnapshot;
      if (map && backToBaseBody) delete map[key];
      else if (map) map[key] = {{
        html,
        title: (!currentArticle.isCustom && liveTitle !== currentArticle.title) ? liveTitle : undefined,
        theme: currentThemeObj && {{name: currentThemeObj.name, primary: currentThemeObj.primary}},
        coverUrl: imgs.length ? imgs[0].src : currentArticle.cover,
        imgCount: imgs.length,
        baseRev: map[key] ? (map[key].baseRev ?? '') : currentRev(currentArticle, currentStyle),
        updatedAt: new Date().toISOString(),
      }};
      if (!map || !saveEdits(map)) {{
        updateDraftStatus(true, '修改未保存');
        refreshSideImageList();
        return false;
      }}
      savedSnapshot = html;
      storedDraftSnapshot = JSON.stringify(map[key] ?? null);
      const allBackToBase = backToBaseBody && !titleCustomNow;
      updateDraftStatus(false, allBackToBase ? '' : '已自动保存本地修改');
      document.getElementById('detail-reset-btn').style.display = allBackToBase ? 'none' : 'inline-block';
      document.getElementById('sync-banner').style.display =
        map[key] && map[key].baseRev !== currentRev(currentArticle, currentStyle) ? 'flex' : 'none';
      refreshSideImageList();
      return true;
    }}

    function resetCurrentEdit() {{
      if (!currentArticle) return;
      if (!window.confirm('还原默认稿将删除这一版的本地正文与标题修改，是否继续？')) return;
      const map = loadEdits(true);
      if (!map) return;
      const key = editKey(currentArticle.id, currentStyle);
      if (hasDraftConflict(map, key)) return;
      delete map[key];
      for (const mode of ['original', 'editorial']) {{
        const mk = editKey(currentArticle.id, mode);
        if (isUsableDraft(map[mk]) && map[mk].title) delete map[mk].title;
      }}
      if (!saveEdits(map)) return;
      const tMap = loadTitles(true);
      if (tMap && currentArticle.id in tMap) {{
        delete tMap[currentArticle.id];
        saveTitles(tMap);
      }}
      cancelPendingSave();
      hideImgActionBar();
      hideBlockInsertBar();
      window.__hlUnlockAll = false;
      syncUnlockUi();
      const el = document.getElementById('detail-content');
      el.setAttribute('contenteditable', 'false');
      const isPhonePrev = document.body.classList.contains('phone-preview-mode');
      document.getElementById('detail-title').setAttribute('contenteditable', isPhonePrev ? 'false' : 'true');
      document.getElementById('detail-edit-btn').textContent = '开启直接编辑';
      document.getElementById('detail-edit-btn').classList.remove('editing-on');
      document.getElementById('fmt-bar').classList.remove('open');
      renderDetail();
      renderGrid();
      showToast('已还原默认标题与当前版式底稿');
    }}

    function toggleCurrentStatus() {{
      if (!currentArticle) return;
      const next = getStatus(currentArticle) === 'done' ? 'todo' : 'done';
      if (!setStatus(currentArticle.id, next)) return;
      // Remounting the article here would discard keystrokes pending the 350 ms save.
      document.getElementById('info-status').textContent = next === 'done' ? '已发布' : '待发布';
      document.getElementById('side-toggle-status').textContent = next === 'done' ? '改回待发布' : '标记为已发布';
      renderKpis();
      renderPills();
      renderGrid();
      showToast(next === 'done' ? '已归档至「已发布」（返回列表后仅在「已发布」可见）' : '已移回「待发布」列表');
    }}

    function copyDetailRich() {{
      hideImgActionBar();
      hideBlockInsertBar();
      flushPendingSave();
      const el = document.getElementById('detail-content');
      applyDynamicTime(el, getActivePublishDate());
      copyHtmlPayload(getCleanDetailHtml({{ unwrapTime: true }}), el.innerText);
    }}

    function copyDetailSource() {{
      hideImgActionBar();
      hideBlockInsertBar();
      flushPendingSave();
      copyPlainText(getCleanDetailHtml({{ unwrapTime: true }}).trim(), 'HTML 源码已复制');
    }}

    function copyDetailTitle() {{
      if (!currentArticle) return;
      flushPendingSave();
      copyPlainText(effectiveTitle(currentArticle), '标题已复制');
    }}

    function copyCoverUrl() {{
      if (!currentArticle) return;
      const img = getReplaceableImages(document.getElementById('detail-content'))[0];
      if (!img) {{ showToast('当前版式没有正文配图'); return; }}
      copyPlainText(img.src, '首图链接已复制');
    }}

    function downloadStandalone() {{
      if (!currentArticle) return;
      hideImgActionBar();
      hideBlockInsertBar();
      flushPendingSave();
      const bodyHtml = getCleanDetailHtml({{ unwrapTime: true }});
      const modeLabel = currentStyle === 'original' ? '多色差异版式' : '海荔期刊体';
      const frameW = currentViewport === 'desktop' ? '718px' : '390px';
      const pad = currentStyle === 'editorial' ? '24px 0px 36px' : '24px 16px 36px';
      const hdrPad = currentStyle === 'editorial' ? '0 22px 14px' : '0 2px 12px';
      const safeTitle = escapeHtml(effectiveTitle(currentArticle)).replace(/<\//g, '<\\/');
      const liveStats = computeBodyWordStats(document.getElementById('detail-content'));
      const fileContent = `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"><meta name="referrer" content="no-referrer"><meta name="robots" content="noindex, nofollow"><title>${{safeTitle}}</title></head><body style="margin:0;padding:0 0 48px;background:#ECEAE4;font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;"><div style="position:sticky;top:0;z-index:999;margin:0 0 20px;display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;align-items:center;padding:10px 16px;background:#1E2E4F;color:#fff;font-size:13px;"><div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px;"><span>海荔留学 · ${{modeLabel}}</span><span style="padding:2px 9px;border-radius:4px;background:rgba(255,255,255,0.14);border:1px solid rgba(201,167,112,0.65);color:#FDF0D8;font-weight:700;font-size:12px;">正文 ${{liveStats.total}} 字 · 约 ${{liveStats.mins}} 分钟</span></div><button onclick="copyArt()" style="background:#C9A770;color:#1E2E4F;border:0;border-radius:5px;padding:6px 14px;font-weight:700;cursor:pointer;">一键复制富文本（粘进公众号）</button></div><div style="box-sizing:border-box;width:100%;max-width:${{frameW}};margin:0 auto;background:#fff;padding:${{pad}};border-radius:6px;box-shadow:0 6px 24px rgba(0,0,0,0.08);"><div style="padding:${{hdrPad}};border-bottom:1px solid #f0ece5;margin-bottom:10px;"><h1 style="font-size:20px;margin:0 0 8px;color:#000000;">${{safeTitle}}</h1><div style="padding:5px 9px;margin:0 0 6px;background:#F6F4EF;border:1px solid #E5DFD3;border-radius:4px;font-size:12px;color:#1E2E4F;"><strong>正文字数：${{liveStats.total}} 字</strong>（中文 ${{liveStats.cjk}} 字 · 含标点 ${{liveStats.chars}} 字符） · 结构：${{escapeHtml(currentArticle.category)}}</div><p style="font-size:12px;color:#8a8a8a;margin:0;">复制时不含本标题栏与字数统计条</p></div><div id="art">${{bodyHtml}}</div></div><script>async function copyArt(){{const n=document.getElementById('art');try{{await navigator.clipboard.write([new ClipboardItem({{'text/html':new Blob([n.innerHTML],{{type:'text/html'}}),'text/plain':new Blob([n.innerText],{{type:'text/plain'}})}})]);alert('富文本已复制，可直接 Ctrl+V / Cmd+V 粘进公众号后台');}}catch(e){{const r=document.createRange();r.selectNodeContents(n);const s=window.getSelection();s.removeAllRanges();s.addRange(r);let ok=false;try{{ok=document.execCommand('copy');}}catch(_){{}}s.removeAllRanges();alert(ok?'已复制富文本':'复制失败，请检查剪贴板权限');}}}}<\\/script></body></html>`;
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

    // ===== Whole-Article Multi-Color Theme, Chapter Template & Card Surface Switchers =====
    function applyThemeObjectToDom(t, tidLabel) {{
      const root = document.getElementById('detail-content');
      if (!root || !currentArticle) return;
      pushFmtHistory();
      const rootSec = root.querySelector(':scope > section');
      if (rootSec && tidLabel) {{
        rootSec.setAttribute('data-hl-theme', tidLabel);
        if (tidLabel === 'custom') rootSec.setAttribute('data-hl-custom-color', t.primary);
        else rootSec.removeAttribute('data-hl-custom-color');
      }}
      currentThemeObj = t;
      // Theme changes paint only decorative surfaces, not the copy or chapter title.
      const intro = root.querySelector('[data-hl-opening-subtitle]')?.nextElementSibling;
      if (intro && intro.hasAttribute('data-hl-card')) {{
        if (intro.style.backgroundColor) intro.style.backgroundColor = t.soft;
        const panel = intro.querySelector(':scope > section:last-child');
        if (panel?.style.backgroundColor) panel.style.backgroundColor = t.soft;
        if (panel?.style.borderStyle) panel.style.borderColor = t.accent;
        if (intro.style.borderTopWidth) intro.style.borderTopColor = t.primary;
        if (intro.style.borderLeftWidth) intro.style.borderLeftColor = t.primary;
      }}
      root.querySelectorAll('[data-hl-t="bg"]').forEach(el => {{
        el.style.backgroundColor = t.hl;
        if (el.tagName === 'TR') {{
          el.querySelectorAll('th').forEach(th => {{ th.style.borderColor = t.primary; }});
        }}
      }});
      root.querySelectorAll('[data-hl-t="hl"]').forEach(el => {{
        if (el.style.background && el.style.background.includes('linear-gradient')) {{
          el.style.background = `linear-gradient(180deg, rgba(255,255,255,0) 56%, ${{t.hl}} 56%)`;
        }} else if (el.style.backgroundColor) {{
          el.style.backgroundColor = t.hl;
        }} else {{
          el.style.borderBottomColor = t.accent;
        }}
      }});
      const saved = persistCurrentEdit();
      renderThemeAndCardControls();
      return saved;
    }}

    function applyArticleTheme(tid) {{
      const t = STUDIO.themes[tid];
      if (!t) return;
      if (applyThemeObjectToDom(t, tid)) showToast('已切换整篇主题色：' + t.name);
    }}

    function customTheme(hex) {{
      return {{
        name: '自选色 ' + hex.toUpperCase(),
        primary: hex,
        dark: hex,
        accent: '#D99B26',
        soft: readablePaper(hex),
        warm: '#FAF5EC',
        border: '#D5D5D5',
        tag: hex,
        hl: readablePaper(hex),
      }};
    }}
    function applyCustomArticleTheme(hex) {{
      if (hex) applyThemeObjectToDom(customTheme(hex), 'custom');
    }}

    function paintSingleCardEl(card, tn) {{
      if (!card || !tn) return;
      const tbl = card.tagName === 'TABLE' ? card : card.querySelector('table');
      if (tbl) {{
        tbl.querySelectorAll('tr').forEach((row, i) => {{
          row.style.backgroundColor = i === 0 ? tn.head_bg : (i % 2 ? tn.bg : '#fff');
          row.querySelectorAll('th, td').forEach(cell => {{ cell.style.borderColor = tn.border; }});
        }});
        return;
      }}
      const kids = Array.from(card.children).filter(c => c.tagName === 'SECTION');
      if (kids.length === 2 && card.style.overflow === 'hidden') {{
        card.style.borderColor = tn.border;
        kids[0].style.backgroundColor = tn.head_bg;
        kids[0].style.borderBottomColor = tn.border;
        kids[1].style.backgroundColor = tn.bg;
        return;
      }}
      if (kids.length === 2 && kids[0].style.marginBottom.startsWith('-')) {{
        const sp = kids[0].querySelector('span');
        if (sp) {{ sp.style.borderColor = tn.border; sp.style.backgroundColor = tn.head_bg; }}
        kids[1].style.backgroundColor = tn.bg;
        kids[1].style.borderColor = tn.border;
        return;
      }}
      card.style.backgroundColor = tn.bg;
      if (card.style.borderColor) card.style.borderColor = tn.border;
      if (card.style.borderTopWidth && card.style.borderTopWidth !== '0px') card.style.borderTopColor = tn.accent;
      if (card.style.borderLeftWidth && card.style.borderLeftWidth !== '0px') card.style.borderLeftColor = tn.accent;
    }}

    function applyCardTone(toneId) {{
      const tn = STUDIO.cardTones[toneId];
      if (!tn || !currentArticle) return;
      const root = document.getElementById('detail-content');
      if (selectedCardEl && root.contains(selectedCardEl)) {{
        pushFmtHistory();
        paintSingleCardEl(selectedCardEl, tn);
        if (persistCurrentEdit()) showToast('已将选中卡片换成：' + tn.name);
      }} else {{
        const allCards = Array.from(root.querySelectorAll('[data-hl-card="1"]'));
        if (!allCards.length) {{ showToast('当前正文没有卡片模块'); return; }}
        pushFmtHistory();
        allCards.forEach(c => paintSingleCardEl(c, tn));
        if (persistCurrentEdit()) showToast('已将本篇全部卡片换成：' + tn.name + '（点单张卡片可单独换色）');
      }}
    }}

    function applyCustomCardBg(hex) {{
      if (!hex || !currentArticle) return;
      hex = readablePaper(hex);
      const customTn = {{ name: '自选底色', bg: hex, border: '#D8D2C7', accent: (currentThemeObj && currentThemeObj.primary) || '#32436F', head_bg: hex, dark: false }};
      const root = document.getElementById('detail-content');
      if (selectedCardEl && root.contains(selectedCardEl)) {{
        pushFmtHistory();
        paintSingleCardEl(selectedCardEl, customTn);
        persistCurrentEdit();
      }} else {{
        showToast('请先点击正文里的任意一张卡片，再调自选卡片底色');
      }}
    }}

    function remixAllCardTones() {{
      const root = document.getElementById('detail-content');
      if (!root || !currentArticle) return;
      const allCards = Array.from(root.querySelectorAll('[data-hl-card="1"]'));
      if (!allCards.length) return;
      const lightKeys = ['cream', 'amber', 'mint', 'peach', 'sage', 'rose', 'lavender', 'sand', 'sky'];
      const offset = Math.floor(Math.random() * lightKeys.length);
      pushFmtHistory();
      allCards.forEach((c, idx) => {{
        const k = lightKeys[(offset + idx * 2) % lightKeys.length];
        paintSingleCardEl(c, STUDIO.cardTones[k]);
      }});
      if (persistCurrentEdit()) showToast('已为本篇 ' + allCards.length + ' 张卡片自动混搭暖米/淡金/薄荷/珊瑚等多彩底色');
    }}

    function openSpec() {{
      hideImgActionBar();
      hideBlockInsertBar();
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

    function swapCoverFromGrid(artId) {{
      const art = STUDIO.articles.find(x => x.id === artId);
      if (!art) return;
      pendingGridSnapshot = gridCoverSnapshots.get(artId);
      if (!pendingGridSnapshot) return;
      pendingGridArtId = artId;
      pendingImgMode = 'gridCover';
      pendingImgTarget = null;
      openGalleryModal(null, 'gridCover');
    }}

    function applyGridCoverSwap(newSrc, newCaption) {{
      const art = STUDIO.articles.find(x => x.id === pendingGridArtId);
      if (!art || !pendingGridSnapshot) return false;
      const map = loadEdits(true);
      if (!map) return false;
      // Another tab may have changed either the visible style or its content since the card was rendered.
      const {{ mode, key, version }} = coverSnapshot(art.id, map);
      if (key in map && !isUsableDraft(map[key])) {{
        showToast('本地草稿异常，已保留原记录，未更换封面');
        return false;
      }}
      if (pendingGridSnapshot.key !== key || pendingGridSnapshot.version !== version) {{
        closeGalleryModal();
        renderGrid();
        showToast('这篇草稿已在其他标签页更新，未更换封面。请核对最新稿后重新选择。');
        return false;
      }}
      const saved = map[key];
      const tmp = document.createElement('div');
      mountArticle(tmp, art, mode, saved);
      const imgs = getReplaceableImages(tmp);
      if (imgs.length) {{
        replacePhoto(imgs[0], newSrc, newCaption);
      }} else {{
        const block = buildInsertedImageBlock({{dataUrl: newSrc}}, newCaption, mode);
        insertBodyPhoto(tmp.firstElementChild, block, null);
      }}
      map[key] = {{
        html: tmp.innerHTML,
        theme: saved?.theme,
        coverUrl: newSrc,
        imgCount: imgs.length || 1,
        baseRev: saved ? (saved.baseRev ?? '') : currentRev(art, mode),
        updatedAt: new Date().toISOString(),
      }};
      if (!saveEdits(map)) return false;
      pendingGridArtId = null;
      pendingGridSnapshot = null;
      renderGrid();
      showToast('已更新该篇封面与首张配图' + (mode === 'editorial' ? '（期刊体草稿）' : ''));
      return true;
    }}

    function startInlineCardTitleEdit(id) {{
      const card = Array.from(document.querySelectorAll('#card-grid article.card[data-id]')).find(c => c.dataset.id === id);
      const art = STUDIO.articles.find(x => x.id === id);
      const h2 = card?.querySelector('.card-title');
      if (!art || !h2) return;
      h2.setAttribute('contenteditable', 'true');
      h2.setAttribute('spellcheck', 'false');
      h2.style.outline = '2px solid #32436F';
      h2.style.outlineOffset = '2px';
      h2.style.background = '#FFFDF7';
      h2.style.borderRadius = '4px';
      h2.style.padding = '2px 4px';
      h2.style.cursor = 'text';
      h2.focus();
      const r = document.createRange();
      r.selectNodeContents(h2);
      r.collapse(false);
      const sel = window.getSelection();
      if (sel) {{ sel.removeAllRanges(); sel.addRange(r); }}
      const finish = () => {{
        h2.removeEventListener('blur', finish);
        h2.removeEventListener('keydown', onKey);
        h2.removeEventListener('paste', onPaste);
        const val = (h2.textContent || '').replace(/\\s+/g, ' ').trim() || effectiveTitle(art);
        h2.removeAttribute('contenteditable');
        h2.style.outline = '';
        h2.style.outlineOffset = '';
        h2.style.background = '';
        h2.style.padding = '';
        h2.style.cursor = '';
        if (persistArticleTitle(art, val)) {{
          renderGrid();
          showToast('标题已更新并自动保存');
        }}
      }};
      const onKey = ev => {{
        if (ev.key === 'Enter') {{
          ev.preventDefault();
          h2.blur();
        }} else if (ev.key === 'Escape') {{
          ev.preventDefault();
          h2.textContent = effectiveTitle(art);
          h2.blur();
        }}
      }};
      const onPaste = ev => {{
        ev.preventDefault();
        ev.stopPropagation();
        const txt = (ev.clipboardData?.getData('text/plain') || '').replace(/\\s+/g, ' ').trim();
        if (txt) document.execCommand('insertText', false, txt);
      }};
      h2.addEventListener('blur', finish);
      h2.addEventListener('keydown', onKey);
      h2.addEventListener('paste', onPaste);
      showToast('可直接自由输入新标题（回车或点空白处自动保存）');
    }}

    let pendingTitleModalArtId = null;
    function syncTitleModalCounter() {{
      const ta = document.getElementById('title-modal-input');
      const cnt = document.getElementById('title-modal-counter');
      if (!ta || !cnt) return;
      const len = (ta.value || '').replace(/\\s+/g, ' ').trim().length;
      cnt.textContent = `当前 ${{len}} 字（公众号上限 64 字）`;
      cnt.style.color = len > 64 ? '#C43B2B' : '#666';
    }}
    function openTitleEditModal(id) {{
      const art = STUDIO.articles.find(x => x.id === (id || currentArticle?.id));
      if (!art) return;
      flushPendingSave();
      pendingTitleModalArtId = art.id;
      const ta = document.getElementById('title-modal-input');
      const rst = document.getElementById('title-modal-reset');
      ta.value = effectiveTitle(art);
      if (rst) rst.style.display = art.isCustom ? 'none' : 'inline-block';
      syncTitleModalCounter();
      document.getElementById('title-modal').classList.add('open');
      setTimeout(() => {{
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);
      }}, 20);
    }}
    function closeTitleEditModal() {{
      document.getElementById('title-modal').classList.remove('open');
      pendingTitleModalArtId = null;
    }}
    function saveTitleFromModal() {{
      const art = STUDIO.articles.find(x => x.id === pendingTitleModalArtId);
      if (!art) {{ closeTitleEditModal(); return; }}
      const ta = document.getElementById('title-modal-input');
      const next = (ta?.value || '').replace(/\\s+/g, ' ').trim();
      if (!next) {{ showToast('标题不能为空'); ta?.focus(); return; }}
      if (!persistArticleTitle(art, next)) return;
      if (currentArticle && currentArticle.id === art.id) {{
        const titleEl = document.getElementById('detail-title');
        if (titleEl) titleEl.textContent = effectiveTitle(art);
        const savedBody = !!getSavedEdit(art, currentStyle);
        const titleCust = hasCustomTitle(art);
        updateDraftStatus(false, (savedBody || titleCust || art.isCustom) ? '已自动保存本地修改' : '');
        document.getElementById('detail-reset-btn').style.display = (savedBody || titleCust) ? 'inline-block' : 'none';
      }}
      renderGrid();
      closeTitleEditModal();
      showToast('标题已保存');
    }}
    function resetTitleFromModal() {{
      const art = STUDIO.articles.find(x => x.id === pendingTitleModalArtId);
      if (!art) return;
      const ta = document.getElementById('title-modal-input');
      if (ta) {{
        ta.value = art.title;
        syncTitleModalCounter();
        ta.focus();
      }}
    }}
    document.getElementById('title-modal-input').addEventListener('input', syncTitleModalCounter);
    document.getElementById('title-modal-input').addEventListener('keydown', e => {{
      if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {{
        e.preventDefault();
        saveTitleFromModal();
      }}
    }});

    document.getElementById('card-grid').addEventListener('click', e => {{
      if (e.target.closest('.card-title[contenteditable="true"]')) {{
        e.stopPropagation();
        return;
      }}
      const btn = e.target.closest('button[data-action]');
      if (btn) {{
        e.stopPropagation();
        const id = btn.dataset.id;
        if (btn.dataset.action === 'toggle-status') quickToggleStatus(id);
        else if (btn.dataset.action === 'edit-title') startInlineCardTitleEdit(id);
        else if (btn.dataset.action === 'copy-rich') quickCopyRich(id);
        else if (btn.dataset.action === 'swap-cover') swapCoverFromGrid(id);
        else if (btn.dataset.action === 'delete-custom') deleteCustomArticle(id);
        return;
      }}
      const card = e.target.closest('article.card[data-id]');
      if (card) openDetail(card.dataset.id);
    }});
    document.getElementById('search-input').addEventListener('input', e => {{
      searchQuery = e.target.value;
      renderGrid();
    }});

    // ===== Floating Image Toolbar & Built-in Copyright-Free Photo Gallery =====
    const imgActionBar = document.getElementById('img-action-bar');
    let hideBarTimer = null;

    function positionImgBar(img) {{
      if (!img || !document.body.contains(img)) {{ hideImgActionBar(); return; }}
      const r = img.getBoundingClientRect();
      const edge = Number(detailOverlay.style.getPropertyValue('--tools-height').replace('px', '')) || 0;
      if (r.bottom < edge + 30 || r.top > window.innerHeight - 30 || r.width < 40) {{
        imgActionBar.style.display = 'none';
        return;
      }}
      imgActionBar.style.display = 'flex';
      const top = Math.max(edge + 4, Math.min(window.innerHeight - imgActionBar.offsetHeight - 8, r.top + 8));
      const left = Math.max(8, Math.min(detailOverlay.clientWidth, r.right) - imgActionBar.offsetWidth - 8);
      imgActionBar.style.top = top + 'px';
      imgActionBar.style.left = left + 'px';
    }}

    function showImgActionBar(img) {{
      clearTimeout(hideBarTimer);
      if (activeHoverImg && activeHoverImg !== img) activeHoverImg.classList.remove('hl-img-hover');
      activeHoverImg = img;
      img.classList.add('hl-img-hover');
      positionImgBar(img);
    }}

    function hideImgActionBar() {{
      clearTimeout(hideBarTimer);
      if (activeHoverImg) activeHoverImg.classList.remove('hl-img-hover');
      activeHoverImg = null;
      imgActionBar.style.display = 'none';
    }}

    imgActionBar.addEventListener('mouseenter', () => clearTimeout(hideBarTimer));
    imgActionBar.addEventListener('mouseleave', () => {{
      hideBarTimer = setTimeout(hideImgActionBar, 260);
    }});

    const blockInsertBar = document.getElementById('block-insert-bar');
    let activeInsertBlock = null;
    let activeTableCell = null;

    function isEditableInsertBlock(block) {{
      const article = detailContentEl.firstElementChild;
      if (!article || !block || block.parentElement !== article) return false;
      if (window.__hlUnlockAll) return true;
      const endStart = firstEnding(article);
      if (endStart) {{
        for (let el = endStart; el; el = el.nextElementSibling) {{
          if (el === block) return false;
        }}
      }}
      if (block === article.firstElementChild && block.querySelector('img[data-hl-fixed]')) return false;
      return true;
    }}

    function syncTableRowButtons(block) {{
      const tbl = block ? (block.tagName === 'TABLE' ? block : block.querySelector('table')) : null;
      const show = !!tbl;
      const sep = document.getElementById('blk-tbl-sep');
      const addB = document.getElementById('blk-row-add');
      const delB = document.getElementById('blk-row-del');
      if (sep) sep.style.display = show ? 'inline-block' : 'none';
      if (addB) addB.style.display = show ? 'inline-block' : 'none';
      if (delB) delB.style.display = show ? 'inline-block' : 'none';
    }}

    function setActiveEditBlock(block) {{
      detailContentEl.querySelectorAll('.hl-blk-active').forEach(n => n.classList.remove('hl-blk-active'));
      if (!block || detailContentEl.getAttribute('contenteditable') !== 'true' || !isEditableInsertBlock(block)) {{
        activeInsertBlock = null;
        activeTableCell = null;
        syncTableRowButtons(null);
        blockInsertBar.style.display = 'none';
        return;
      }}
      activeInsertBlock = block;
      block.classList.add('hl-blk-active');
      syncTableRowButtons(block);
      positionBlockInsertBar(block);
    }}

    function positionBlockInsertBar(block) {{
      if (!block || !document.body.contains(block) || detailContentEl.getAttribute('contenteditable') !== 'true') {{
        blockInsertBar.style.display = 'none';
        return;
      }}
      const r = block.getBoundingClientRect();
      const edge = Number(detailOverlay.style.getPropertyValue('--tools-height').replace('px', '')) || 56;
      if (r.bottom < edge + 8 || r.top > window.innerHeight - 16 || r.width < 40) {{
        blockInsertBar.style.display = 'none';
        return;
      }}
      blockInsertBar.style.display = 'flex';
      const bw = blockInsertBar.offsetWidth || 290;
      const left = Math.max(8, Math.min(window.innerWidth - bw - 8, r.right - bw));
      const top = Math.max(edge + 4, Math.min(window.innerHeight - 36, r.top - 28));
      blockInsertBar.style.left = left + 'px';
      blockInsertBar.style.top = top + 'px';
    }}

    function hideBlockInsertBar() {{
      detailContentEl.querySelectorAll('.hl-blk-active').forEach(n => n.classList.remove('hl-blk-active'));
      activeInsertBlock = null;
      blockInsertBar.style.display = 'none';
    }}

    function commitBlockChange(focusBlock, toastMsg) {{
      lockFixedBlocks(detailContentEl);
      repairChapterMarkers(detailContentEl);
      pushFmtHistory();
      persistCurrentEdit();
      refreshSideImageList();
      refreshLiveWordCount();
      if (focusBlock && isEditableInsertBlock(focusBlock)) {{
        setActiveEditBlock(focusBlock);
      }} else {{
        hideBlockInsertBar();
      }}
      if (toastMsg) showToast(toastMsg);
    }}

    function quickInsertAroundBlock(position) {{
      if (!activeInsertBlock || !isEditableInsertBlock(activeInsertBlock)) return;
      ensureEditActive();
      pushFmtHistory();
      const target = activeInsertBlock;
      const p = insertBodyParagraphAround(target, position, detailContentEl);
      const newTop = p ? topBlockOf(p, detailContentEl) : null;
      commitBlockChange(newTop, position === 'before' ? '已在上方插入空行' : '已在下方插入空行');
    }}

    function insertImageBelowBlock() {{
      if (!activeInsertBlock || !isEditableInsertBlock(activeInsertBlock)) {{
        triggerAddNewImage('local');
        return;
      }}
      ensureEditActive();
      const target = activeInsertBlock;
      const inp = document.getElementById('img-file-input');
      inp.onchange = async () => {{
        const files = Array.from(inp.files || []);
        inp.value = '';
        if (!files.length) return;
        await handleImageFiles(files, target, 'insert', 'after');
      }};
      inp.click();
    }}

    function moveActiveBlock(dir) {{
      if (!activeInsertBlock || !isEditableInsertBlock(activeInsertBlock)) return;
      const article = detailContentEl.firstElementChild;
      if (!article) return;
      const blk = activeInsertBlock;
      const sib = dir < 0 ? blk.previousElementSibling : blk.nextElementSibling;
      if (!sib || !isEditableInsertBlock(sib)) {{
        showToast(dir < 0 ? '已经到正文最顶部了' : '已经到固定结尾上方了');
        return;
      }}
      pushFmtHistory();
      if (dir < 0) article.insertBefore(blk, sib);
      else article.insertBefore(sib, blk);
      blk.scrollIntoView?.({{ block: 'nearest' }});
      commitBlockChange(blk, dir < 0 ? '已上移区块' : '已下移区块');
    }}

    function duplicateActiveBlock() {{
      if (!activeInsertBlock || !isEditableInsertBlock(activeInsertBlock)) return;
      const article = detailContentEl.firstElementChild;
      if (!article) return;
      const blk = activeInsertBlock;
      pushFmtHistory();
      const copy = blk.cloneNode(true);
      copy.classList.remove('hl-blk-active', 'hl-card-selected');
      copy.querySelectorAll('[data-hl-ui-locked]').forEach(n => {{
        n.removeAttribute('contenteditable');
        n.removeAttribute('data-hl-ui-locked');
      }});
      article.insertBefore(copy, blk.nextSibling);
      copy.scrollIntoView?.({{ block: 'nearest' }});
      commitBlockChange(copy, '已复制当前区块到下方');
    }}

    function deleteActiveBlock() {{
      if (!activeInsertBlock || !isEditableInsertBlock(activeInsertBlock)) return;
      const blk = activeInsertBlock;
      const nextFocus = isEditableInsertBlock(blk.nextElementSibling)
        ? blk.nextElementSibling
        : (isEditableInsertBlock(blk.previousElementSibling) ? blk.previousElementSibling : null);
      pushFmtHistory();
      blk.remove();
      commitBlockChange(nextFocus, '已删除当前区块（Cmd+Z 可撤销）');
    }}

    function addTableRowBelow() {{
      if (!activeInsertBlock) return;
      ensureEditActive();
      const tbl = activeInsertBlock.tagName === 'TABLE' ? activeInsertBlock : activeInsertBlock.querySelector('table');
      if (!tbl) return;
      const activeRow = (activeTableCell && tbl.contains(activeTableCell)) ? activeTableCell.closest('tr') : null;
      const allRows = Array.from(tbl.querySelectorAll('tr'));
      const refRow = activeRow || allRows[allRows.length - 1];
      if (!refRow) return;
      pushFmtHistory();
      const clone = refRow.cloneNode(true);
      clone.removeAttribute('data-hl-t');
      Array.from(clone.children).forEach(cell => {{
        if (cell.tagName === 'TH') {{
          const td = document.createElement('td');
          td.setAttribute('style', cell.getAttribute('style') || 'padding: 9px 10px; border: 1px solid #E2D9CC; font-size: 13.5px; line-height: 1.65; color: #3E3E3E; box-sizing: border-box;');
          td.style.backgroundColor = '#FFFFFF';
          td.style.color = '#3E3E3E';
          td.style.fontWeight = '400';
          td.innerHTML = '新行内容';
          cell.replaceWith(td);
        }} else {{
          cell.innerHTML = '新行内容';
        }}
      }});
      clone.style.backgroundColor = '#FFFFFF';
      refRow.after(clone);
      const firstCell = clone.querySelector('td, th');
      if (firstCell) {{
        activeTableCell = firstCell;
        const r = document.createRange();
        r.selectNodeContents(firstCell);
        const sel = window.getSelection();
        if (sel) {{ sel.removeAllRanges(); sel.addRange(r); }}
        detailContentEl.focus({{ preventScroll: true }});
      }}
      commitBlockChange(activeInsertBlock, '已在下方新增一行表格');
    }}

    function deleteActiveTableRow() {{
      if (!activeInsertBlock) return;
      ensureEditActive();
      const tbl = activeInsertBlock.tagName === 'TABLE' ? activeInsertBlock : activeInsertBlock.querySelector('table');
      if (!tbl) return;
      const allRows = Array.from(tbl.querySelectorAll('tr'));
      if (allRows.length <= 2) {{
        showToast('表格至少保留表头与 1 行数据；如需删整表请点右侧「删除」');
        return;
      }}
      let targetRow = (activeTableCell && tbl.contains(activeTableCell)) ? activeTableCell.closest('tr') : allRows[allRows.length - 1];
      if (targetRow === allRows[0] && targetRow.querySelector('th')) {{
        targetRow = allRows[allRows.length - 1];
      }}
      pushFmtHistory();
      targetRow.remove();
      activeTableCell = null;
      commitBlockChange(activeInsertBlock, '已删除表格行（Cmd+Z 可撤销）');
    }}

    function insertXiumiModule(kind) {{
      ensureEditActive();
      const article = detailContentEl.firstElementChild;
      if (!article) return;
      if (kind === 'img') {{
        insertImageBelowBlock();
        return;
      }}
      let ref = (activeInsertBlock && isEditableInsertBlock(activeInsertBlock)) ? activeInsertBlock : null;
      const endStart = firstEnding(article);
      const isEditorial = currentStyle === 'editorial';
      const theme = STUDIO.themes[currentArticle?.theme || currentArticle?.themeKey || 'navy'] || Object.values(STUDIO.themes)[0];
      pushFmtHistory();

      let el;
      let focusEl = null;
      if (kind === 'para') {{
        el = createCleanBodyParagraphSection(article, 'justify');
        focusEl = el.querySelector('p');
        if (focusEl) focusEl.textContent = '在这里输入正文内容...';
      }} else if (kind === 'section') {{
        const usedNums = Array.from(article.querySelectorAll('[data-hl-sec]')).map(s => parseInt(s.getAttribute('data-hl-sec') || '0', 10)).filter(n => n >= 1 && n <= 5);
        const nextNum = Math.min(5, (usedNums.length ? Math.max(...usedNums) + 1 : 1));
        const key = String(nextNum).padStart(2, '0');
        const tplHtml = STUDIO.sectionHeaders?.[isEditorial ? 'editorial' : 'original']?.[key];
        const tmp = document.createElement('div');
        tmp.innerHTML = tplHtml || `<section data-hl-sec="${{key}}" style="margin:24px 2px 12px;"><p data-hl-sec-title="1" style="margin:0;font-size:20px;font-weight:700;color:#32436F;">在这里输入新章节标题</p></section>`;
        el = tmp.firstElementChild;
        focusEl = el?.querySelector('[data-hl-sec-title]') || el?.querySelector('p');
      }} else if (kind === 'table') {{
        el = document.createElement('section');
        const pad = isEditorial ? 'padding: 6px 22px 18px;' : 'margin: 14px 2px 18px;';
        el.setAttribute('data-hl-card', '1');
        el.setAttribute('style', `${{pad}} box-sizing: border-box;`);
        el.innerHTML = `<table style="width: 100%; border-collapse: collapse; font-size: 13.5px; line-height: 1.65; color: #3E3E3E; box-sizing: border-box;"><tr data-hl-t="bg" style="background-color: ${{theme.hl || '#EFECE6'}};"><th style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}}; color: #32436F; font-weight: 700; text-align: left;">对比维度</th><th style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}}; color: #32436F; font-weight: 700; text-align: left;">路径 A</th><th style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}}; color: #32436F; font-weight: 700; text-align: left;">路径 B</th></tr><tr style="background-color: #FFFFFF;"><td style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}}; font-weight: 700; color: #32436F;">时间与费用</td><td style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}};">点击直接填写</td><td style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}};">点击直接填写</td></tr><tr style="background-color: ${{theme.warm || '#FAF7F0'}};"><td style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}}; font-weight: 700; color: #32436F;">适合人群</td><td style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}};">点击直接填写</td><td style="padding: 9px 10px; border: 1px solid ${{theme.border || '#DDD6C8'}};">点击直接填写</td></tr></table>`;
        focusEl = el.querySelector('td');
      }} else if (kind === 'quote') {{
        el = document.createElement('section');
        if (isEditorial) {{
          el.setAttribute('style', 'padding: 4px 22px 18px; box-sizing: border-box;');
          el.innerHTML = `<section data-hl-card="1" style="border-left: 3px solid #C9A770; background-color: #F8F4EE; padding: 14px 16px; box-sizing: border-box;"><p style="white-space: normal; margin: 0px; padding: 0px; font-size: 16px; line-height: 1.85; letter-spacing: 0.025em; color: #3E3E3E; text-align: justify; box-sizing: border-box;"><strong style="color: #32436F; box-sizing: border-box;">重点提示：</strong>在这里写核心观点或数据结论...</p></section>`;
        }} else {{
          el.setAttribute('data-hl-card', '1');
          el.setAttribute('style', `margin: 14px 2px 18px; background-color: ${{theme.warm}}; border: 1px solid ${{theme.border}}; border-left: 4px solid ${{theme.primary}}; border-radius: 4px; padding: 14px 16px; box-sizing: border-box;`);
          el.innerHTML = '<p style="white-space: normal; margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: #3E3E3E; text-align: justify; box-sizing: border-box;"><strong style="color: #32436F; box-sizing: border-box;">重点提示：</strong>在这里写核心观点或数据结论...</p>';
        }}
        focusEl = el.querySelector('p');
      }} else if (kind === 'label') {{
        el = document.createElement('section');
        if (isEditorial) {{
          el.setAttribute('style', 'padding: 6px 22px 18px; box-sizing: border-box;');
          el.innerHTML = `<section data-hl-card="1" style="border: 1px solid #E2D9CC; border-top: 3px solid #32436F; background-color: #FFFFFF; border-radius: 4px; padding: 16px 18px; box-sizing: border-box;"><p style="margin: 0px 0px 8px; padding: 0px; font-size: 12px; letter-spacing: 0.12em; color: #32436F; font-weight: 700; box-sizing: border-box;">小贴士</p><p style="white-space: normal; margin: 0px; padding: 0px; font-size: 16px; line-height: 1.85; letter-spacing: 0.025em; color: #3E3E3E; text-align: justify; box-sizing: border-box;">在这里补充实操建议或避坑提醒...</p></section>`;
          const ps = el.querySelectorAll('p');
          focusEl = ps[ps.length - 1];
        }} else {{
          el.setAttribute('data-hl-card', '1');
          el.setAttribute('style', 'margin: 16px 2px 18px; box-sizing: border-box;');
          el.innerHTML = `<section style="padding: 0px 14px; margin-bottom: -11px; position: relative; z-index: 1; box-sizing: border-box;"><span style="display: inline-block; padding: 2px 11px; border-radius: 4px; font-size: 13px; background-color: #ffffff; border: 1px solid ${{theme.border}}; color: #32436F; font-weight: 700; box-sizing: border-box;">小贴士</span></section><section style="border: 1px solid ${{theme.border}}; padding: 18px 15px 13px; background-color: ${{theme.soft}}; border-radius: 6px; box-sizing: border-box;"><p style="white-space: normal; margin: 0px; padding: 0px; font-size: 16px; line-height: 2; letter-spacing: 0.5px; color: #3E3E3E; text-align: justify; box-sizing: border-box;">在这里补充实操建议或避坑提醒...</p></section>`;
          focusEl = el.querySelector('p');
        }}
      }} else if (kind === 'divider') {{
        el = document.createElement('section');
        if (isEditorial) {{
          el.setAttribute('style', 'margin: 14px 0px; padding: 8px 22px; text-align: center; box-sizing: border-box;');
          el.innerHTML = '<section style="height: 1px; background-color: #E2D9CC; width: 100%; box-sizing: border-box;"></section>';
        }} else {{
          el.setAttribute('style', 'margin: 14px 0px; padding: 8px 2px; text-align: center; box-sizing: border-box;');
          el.innerHTML = `<section style="height: 1px; background-color: ${{theme.border}}; width: 100%; box-sizing: border-box;"></section>`;
        }}
      }}
      if (!el) return;
      if (ref) article.insertBefore(el, ref.nextSibling);
      else if (endStart) article.insertBefore(el, endStart);
      else article.appendChild(el);
      if (focusEl) {{
        const r = document.createRange();
        r.selectNodeContents(focusEl);
        const s = window.getSelection();
        if (s) {{ s.removeAllRanges(); s.addRange(r); }}
        detailContentEl.focus({{ preventScroll: true }});
      }}
      el.scrollIntoView?.({{ block: 'center' }});
      commitBlockChange(el, '已插入新区块');
    }}

    document.getElementById('detail-content').addEventListener('mouseover', e => {{
      const img = e.target.closest('img');
      if (img) {{
        const valid = getActionableImages(document.getElementById('detail-content'));
        if (valid.includes(img)) showImgActionBar(img);
      }}
    }});
    document.getElementById('detail-content').addEventListener('mouseout', e => {{
      const img = e.target.closest('img');
      if (img && img === activeHoverImg) {{
        hideBarTimer = setTimeout(hideImgActionBar, 320);
      }}
    }});
    function focusDetailTitleEdit() {{
      if (document.body.classList.contains('phone-preview-mode') || !currentArticle) return;
      const titleEl = document.getElementById('detail-title');
      if (!titleEl) return;
      titleEl.setAttribute('contenteditable', 'true');
      titleEl.scrollIntoView?.({{ behavior: 'smooth', block: 'center' }});
      titleEl.focus();
      const r = document.createRange();
      r.selectNodeContents(titleEl);
      r.collapse(false);
      const sel = window.getSelection();
      if (sel) {{ sel.removeAllRanges(); sel.addRange(r); }}
      showToast('可直接自由输入、增删修改主标题（回车完成，自动保存）');
    }}
    document.getElementById('detail-title').addEventListener('dblclick', () => {{
      if (document.body.classList.contains('phone-preview-mode')) return;
      document.getElementById('detail-title').setAttribute('contenteditable', 'true');
      document.getElementById('detail-title').focus();
    }});
    document.getElementById('detail-title').addEventListener('keydown', e => {{
      if (e.isComposing) return;
      if (e.key === 'Enter' && !e.shiftKey) {{
        e.preventDefault();
        e.currentTarget.blur();
        showToast('标题修改已自动保存');
      }}
    }});
    document.getElementById('detail-title').addEventListener('paste', e => {{
      e.preventDefault();
      e.stopPropagation();
      const txt = (e.clipboardData?.getData('text/plain') || '').replace(/\\s+/g, ' ').trim();
      if (txt) document.execCommand('insertText', false, txt);
    }});
    document.getElementById('detail-title').addEventListener('input', () => {{
      if (!currentArticle) return;
      cancelPendingSave();
      const raw = (document.getElementById('detail-title')?.textContent || '').replace(/\\s+/g, ' ').trim();
      if (!raw) return;
      const pending = setTimeout(() => {{
        if (saveTimer === pending) persistCurrentEdit();
      }}, 300);
      saveTimer = pending;
    }});
    document.getElementById('detail-title').addEventListener('blur', () => {{
      if (!currentArticle) return;
      const titleEl = document.getElementById('detail-title');
      const raw = (titleEl?.textContent || '').replace(/\\s+/g, ' ').trim();
      if (!raw && titleEl) {{
        titleEl.textContent = effectiveTitle(currentArticle);
      }}
      persistCurrentEdit();
    }});
    document.getElementById('detail-content').addEventListener('dblclick', e => {{
      if (document.body.classList.contains('phone-preview-mode')) return;
      if (detailContentEl.getAttribute('contenteditable') !== 'true') {{
        toggleEdit();
        const blk = topBlockOf(e.target, detailContentEl);
        if (isEditableInsertBlock(blk)) setActiveEditBlock(blk);
      }}
    }});
    document.getElementById('detail-content').addEventListener('mousedown', e => {{
      if (handleChapterGapMousedown(e, detailContentEl)) {{
        const sel = window.getSelection();
        const blk = sel?.rangeCount ? topBlockOf(sel.getRangeAt(0).startContainer, detailContentEl) : null;
        if (isEditableInsertBlock(blk)) setActiveEditBlock(blk);
        pushFmtHistory();
      }}
    }});
    document.getElementById('detail-content').addEventListener('click', e => {{
      activeTableCell = e.target.closest?.('td, th') || null;
      const img = e.target.closest('img');
      if (img && getActionableImages(document.getElementById('detail-content')).includes(img)) {{
        showImgActionBar(img);
        if (detailContentEl.getAttribute('contenteditable') === 'true') {{
          const blk = topBlockOf(img, detailContentEl);
          if (isEditableInsertBlock(blk)) setActiveEditBlock(blk);
        }}
        return;
      }}
      hideImgActionBar();
      if (detailContentEl.getAttribute('contenteditable') === 'true') {{
        const blk = topBlockOf(e.target, detailContentEl);
        if (isEditableInsertBlock(blk)) setActiveEditBlock(blk);
      }}
      const card = e.target.closest('[data-hl-card="1"]');
      document.querySelectorAll('#detail-content .hl-card-selected').forEach(n => n.classList.remove('hl-card-selected'));
      const lbl = document.getElementById('card-tone-label');
      if (card) {{
        selectedCardEl = card;
        card.classList.add('hl-card-selected');
        if (lbl) lbl.textContent = '已选中当前卡片 → 点右侧色块立即换底色：';
      }} else {{
        selectedCardEl = null;
        if (lbl) lbl.textContent = '卡片换底色（先点正文某张卡片，或一键混搭）：';
      }}
    }});
    document.getElementById('detail-content').addEventListener('keyup', () => {{
      if (detailContentEl.getAttribute('contenteditable') !== 'true') return;
      const sel = window.getSelection();
      if (!sel?.rangeCount) return;
      const node = sel.getRangeAt(0).startContainer;
      activeTableCell = (node.nodeType === 1 ? node : node.parentElement)?.closest?.('td, th') || null;
      const blk = topBlockOf(node, detailContentEl);
      if (isEditableInsertBlock(blk) && blk !== activeInsertBlock) setActiveEditBlock(blk);
    }});
    document.getElementById('detail-overlay').addEventListener('scroll', () => {{
      if (activeHoverImg) positionImgBar(activeHoverImg);
      if (activeInsertBlock) positionBlockInsertBar(activeInsertBlock);
    }});

{article_builder.PHOTO_CREDIT_JS}
    function replacePhoto(img, src, caption, info) {{
      const wrap = img.closest('[data-hl-img-wrap]');
      const before = img.getAttribute('src');
      img.removeAttribute('data-hl-orig-src');
      img.src = src;
      // An old picture's dimensions must not be copied into WeChat with a different one.
      img.removeAttribute('data-w');
      img.removeAttribute('data-ratio');
      if (info?.width && info.ratio) {{
        img.setAttribute('data-w', info.width);
        img.setAttribute('data-ratio', info.ratio);
      }}
      if (!wrap) return;
      let cap = wrap.querySelector('[data-hl-cap]');
      if (!cap) {{
        cap = document.createElement('p');
        cap.setAttribute('data-hl-cap', '1');
        cap.style.cssText = 'margin:10px 0 0;padding:0;text-align:left;font-size:12px;color:#8A8A8A;letter-spacing:0px;line-height:1.6;font-weight:400;box-sizing:border-box;';
        wrap.appendChild(cap);
      }}
      const lookup = key => (STUDIO.freeGallery || []).find(item => item.url === key)?.caption;
      updatePhotoCredit(cap, before, src, lookup, caption);
    }}

    function insertBodyPhoto(article, block, target, position = 'after') {{
      const ending = firstEnding(article);
      if (!target || target === article || !article.contains(target)) {{
        article.insertBefore(block, ending || null);
        return;
      }}
      let anchor = target.nodeType === 1 ? target : target.parentElement;
      if (anchor && anchor.closest('tr, thead, tbody, tfoot')) {{
        anchor = anchor.closest('table');
      }} else if (anchor && anchor.tagName === 'IMG') {{
        anchor = anchor.closest('[data-hl-img-wrap]') || anchor.parentElement;
      }} else if (anchor && !anchor.matches('p, li, blockquote, pre, h1, h2, h3, h4, h5, h6, [data-hl-img-wrap], table, section')) {{
        anchor = anchor.closest('p, li, blockquote, pre, h1, h2, h3, h4, h5, h6, [data-hl-img-wrap], table, section') || anchor;
      }}
      const lockedBox = anchor?.closest('[data-hl-ui-locked]');
      if (lockedBox && lockedBox !== article) anchor = lockedBox;
      if (!anchor || anchor === article || !anchor.parentNode) {{
        article.insertBefore(block, ending || null);
        return;
      }}
      if (anchor.parentElement && anchor.parentElement !== article && block.style) {{
        block.style.margin = '10px 0px 12px';
        block.style.padding = '0px';
      }}
      if (position === 'before') anchor.before(block);
      else anchor.after(block);
    }}

    // The gallery has one cancellable session. Each body photo has its own
    // replacement sequence, shared by direct links, local files and the gallery.
    let photoRequest = 0;
    const photoSlots = new WeakMap();
    function beginPhotoReplacement(img) {{
      if (!img) return () => true;
      const ticket = {{}};
      photoSlots.set(img, ticket);
      return () => photoSlots.get(img) === ticket;
    }}
    function loadPhotoUrl(val, apply, target, fromGallery = false) {{
      const session = fromGallery ? ++photoRequest : null;
      let url;
      try {{ url = new URL(val); }} catch (_) {{}}
      if (!url || url.protocol !== 'https:' || url.username || url.password) {{
        showToast('请使用完整的 https:// 图片直链');
        return;
      }}
      const art = currentArticle;
      const rootSec = detailContentEl.firstElementChild;
      const latest = beginPhotoReplacement(target);
      const canApply = () => (!fromGallery || session === photoRequest) &&
        currentArticle === art && detailContentEl.firstElementChild === rootSec &&
        (!target || detailContentEl.contains(target)) && latest();
      const probe = new Image();
      probe.onload = () => {{ if (canApply()) apply(url.href); }};
      probe.onerror = () => {{ if (canApply()) showToast('图片无法加载，原图和图源未变'); }};
      probe.src = url.href;
    }}

    function imgBarPickLocal() {{
      if (!activeHoverImg) return;
      pendingImgTarget = activeHoverImg;
      pendingImgMode = 'replace';
      document.getElementById('img-file-input').click();
    }}
    function imgBarOpenGallery() {{
      if (!activeHoverImg) return;
      openGalleryModal(activeHoverImg, 'replace');
    }}
    function imgBarPasteUrl(img = activeHoverImg) {{
      if (!img) return;
      const u = prompt('粘贴图片直链（https://...），非图库照片请手动补充图源：', img.src.startsWith('data:') ? '' : img.src);
      if (!u?.trim() || u.trim() === img.src) return;
      const before = img.src;
      loadPhotoUrl(u.trim(), src => {{
        if (img.src === before) applyImageSourceToArticle(src, null, img, 'replace');
      }}, img);
    }}

    function imgBarInsertBelow() {{
      if (!activeHoverImg) return;
      const wrap = activeHoverImg.closest('[data-hl-img-wrap]') || activeHoverImg.parentElement;
      openGalleryModal(wrap, 'insertAfter');
    }}
    function imgBarDelete() {{
      if (!activeHoverImg) return;
      pushFmtHistory();
      const wrap = activeHoverImg.closest('[data-hl-img-wrap]');
      if (wrap) wrap.remove();
      else activeHoverImg.remove();
      activeHoverImg = null;
      hideImgActionBar();
      const saved = persistCurrentEdit();
      refreshLiveWordCount();
      if (saved) showToast('已删除该配图（可点编辑栏 ↩ 撤销）');
    }}

    function openGalleryModal(targetEl, mode = 'replace') {{
      ++photoRequest;
      hideImgActionBar();
      hideBlockInsertBar();
      if (mode !== 'gridCover') {{
        pendingImgTarget = targetEl;
        pendingImgMode = targetEl ? mode : (currentArticle ? 'append' : 'browse');
      }}
      activeGalCat = '全部';
      document.getElementById('gal-custom-url').value = '';
      const browsing = pendingImgMode === 'browse';
      document.getElementById('gal-local').hidden = browsing;
      document.getElementById('gal-custom-url').parentElement.style.display = browsing ? 'none' : 'flex';
      document.getElementById('gal-help').textContent = browsing
        ? '点击照片复制图片链接。打开文章后可直接选图、换图。'
        : '图库照片自动注明图源。本地上传或粘贴未登记链接后，请在正文补充图源。';
      const titleEl = document.getElementById('gal-modal-title');
      if (titleEl) {{
        titleEl.textContent = pendingImgMode === 'browse'
          ? '免版权实拍图库预览（点进任意文章即可一键选用）'
          : (pendingImgMode === 'replace' || pendingImgMode === 'gridCover' ? '选择一张免版权实拍图替换（或上传你电脑里的图）' : '选择一张免版权实拍图插入正文');
      }}
      renderGalleryModal();
      document.getElementById('gallery-modal').classList.add('open');
    }}

    function closeGalleryModal() {{
      ++photoRequest;
      pendingGridArtId = null;
      pendingGridSnapshot = null;
      document.getElementById('gallery-modal').classList.remove('open');
    }}

    function renderGalleryModal() {{
      const list = STUDIO.freeGallery || [];
      const cats = ['全部', ...Array.from(new Set(list.map(x => x.category)))];
      document.getElementById('gal-cat-pills').innerHTML = cats.map(c =>
        `<button class="pill ${{c === activeGalCat ? 'active' : ''}}" style="padding:3px 10px;font-size:11.5px;" onclick="setGalCat('${{escapeHtml(c)}}')">${{escapeHtml(c)}}</button>`
      ).join('');
      const filtered = activeGalCat === '全部' ? list : list.filter(x => x.category === activeGalCat);
      document.getElementById('gal-grid').innerHTML = filtered.map((item, i) => {{
        const realIdx = list.indexOf(item);
        return `
          <div class="gal-item" onclick="pickGalleryPhoto(${{realIdx}})">
            <img src="${{escapeHtml(item.url)}}" alt="${{escapeHtml(item.label)}}" loading="lazy" />
            <div class="gal-item-meta">
              <strong>${{escapeHtml(item.label)}}</strong>
              <span>${{escapeHtml(item.license)}} · ${{escapeHtml(item.category)}}</span>
            </div>
          </div>
        `;
      }}).join('');
    }}

    function setGalCat(c) {{
      activeGalCat = c;
      renderGalleryModal();
    }}

    function pickGalleryPhoto(idx) {{
      const item = (STUDIO.freeGallery || [])[idx];
      if (!item) return;
      if (pendingImgMode === 'browse' && !currentArticle) {{
        copyPlainText(item.url, '已复制该免版权实拍图链接');
        return;
      }}
      if (pendingImgMode === 'gridCover' && pendingGridArtId) {{
        if (applyGridCoverSwap(item.url, item.caption)) closeGalleryModal();
        return;
      }}
      applyImageSourceToArticle(item.url, item.caption);
      closeGalleryModal();
    }}

    document.getElementById('gal-custom-url').addEventListener('input', () => {{ ++photoRequest; }});
    function galUploadLocal() {{
      if (pendingImgMode === 'gridCover') {{
        ++photoRequest;
        document.getElementById('cover-only-input').click();
        return;
      }}
      document.getElementById('img-file-input').click();
      closeGalleryModal();
    }}

    function galApplyUrlInput() {{
      const val = document.getElementById('gal-custom-url').value.trim();
      if (!val) {{ showToast('请先粘贴图片 https:// 链接'); return; }}
      const mode = pendingImgMode, target = pendingImgTarget;
      loadPhotoUrl(val, src => {{
        if (mode === 'gridCover' && pendingGridArtId) {{
          if (applyGridCoverSwap(src)) closeGalleryModal();
          return;
        }}
        applyImageSourceToArticle(src, null, target, mode);
        closeGalleryModal();
      }}, mode === 'replace' ? target : null, true);
    }}

    function applyImageSourceToArticle(src, caption, target = pendingImgTarget, mode = pendingImgMode) {{
      if (!currentArticle || !detailContentEl.firstElementChild) return;
      if (target && !detailContentEl.contains(target)) return;
      if (mode === 'replace' && !getReplaceableImages(detailContentEl).includes(target)) return;
      pushFmtHistory();
      if (mode === 'replace') {{
        photoSlots.delete(target);
        replacePhoto(target, src, caption);
        showToast('已替换配图');
      }} else {{
        const block = buildInsertedImageBlock({{dataUrl: src}}, caption);
        insertBodyPhoto(detailContentEl.firstElementChild, block, mode === 'insertAfter' ? target : null);
        showToast('已插入新配图');
      }}
      if (activeHoverImg === target) hideImgActionBar();
      persistCurrentEdit();
      refreshLiveWordCount();
    }}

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

    function buildInsertedImageBlock(info, caption, mode = currentStyle) {{
      const wrap = document.createElement('section');
      wrap.setAttribute('data-hl-img-wrap', '1');
      wrap.style.cssText = mode === 'editorial' ? 'padding:6px 22px 20px;box-sizing:border-box;' : 'margin:12px 0 16px;box-sizing:border-box;';
      // Assign user URLs via .src, never as markup.
      wrap.innerHTML = '<section style="text-align:center;line-height:0;box-sizing:border-box;"><img data-hl-img="1" style="vertical-align:middle;max-width:100%;width:100%;border-radius:4px;box-sizing:border-box;" _width="100%"></section>';
      replacePhoto(wrap.querySelector('img'), info.dataUrl, caption, info);
      return wrap;
    }}

    function isImageFileObj(f) {{
      if (!f) return false;
      if (f.type && f.type.startsWith('image/')) return true;
      return /\\.(jpe?g|png|webp|gif|bmp|avif)$/i.test(f.name || '');
    }}
    function extractDroppedFiles(dt) {{
      if (!dt) return [];
      const out = [];
      if (dt.files && dt.files.length) {{
        for (const f of Array.from(dt.files)) if (isImageFileObj(f)) out.push(f);
      }}
      if (!out.length && dt.items && dt.items.length) {{
        for (const it of Array.from(dt.items)) {{
          if (it.kind === 'file') {{
            const f = it.getAsFile();
            if (isImageFileObj(f)) out.push(f);
          }}
        }}
      }}
      return out;
    }}
    function extractDroppedImageUrl(dt) {{
      if (!dt) return '';
      const htmlStr = dt.getData ? (dt.getData('text/html') || '') : '';
      const m = htmlStr.match(/<img[^>]+src=["'](https:\\/\\/[^"']+)["']/i);
      if (m && m[1]) return m[1];
      const uri = (dt.getData ? (dt.getData('text/uri-list') || dt.getData('text/plain') || '') : '').trim().split(/\\r?\\n/)[0]?.trim() || '';
      if (/^https:\\/\\/\\S+/i.test(uri) && (/\\.(jpe?g|png|webp|gif|avif)(\\?|$)/i.test(uri) || /images|photo|img|unsplash|pexels|pixabay|wikimedia|xiumi/i.test(uri))) {{
        return uri;
      }}
      return '';
    }}
    function hasDraggableImagePayload(dt) {{
      if (!dt) return false;
      const types = Array.from(dt.types || []);
      return types.includes('Files') || types.includes('text/uri-list') || types.includes('text/html');
    }}

    async function handleImageFiles(files, targetEl, explicitMode, insertPos = 'after') {{
      if (!currentArticle) return;
      const imgFiles = Array.from(files || []).filter(isImageFileObj);
      if (!imgFiles.length) {{
        showToast('请选择图片文件（JPG / PNG / WebP / GIF）');
        return;
      }}
      const root = document.getElementById('detail-content');
      const rootSec = root.firstElementChild;
      if (!rootSec) return;
      const validImgs = getReplaceableImages(root);
      let candidateImg = null;
      if (targetEl && targetEl.tagName === 'IMG' && validImgs.includes(targetEl)) candidateImg = targetEl;
      else if (targetEl && targetEl.closest) {{
        const w = targetEl.closest('[data-hl-img-wrap]');
        const wi = w && w.querySelector('img');
        if (wi && validImgs.includes(wi)) candidateImg = wi;
      }}
      const replaceTarget = (explicitMode === 'replace' || (!explicitMode && candidateImg)) && candidateImg ? candidateImg : null;

      if (explicitMode === 'replace' && !replaceTarget) return;
      const art = currentArticle;
      let anchor = targetEl && root.contains(targetEl) ? targetEl : null;
      let nextPos = insertPos === 'before' ? 'before' : 'after';
      const latest = beginPhotoReplacement(replaceTarget);
      hideImgActionBar();
      for (let i = 0; i < imgFiles.length; i++) {{
        try {{
          const info = await compressImageFile(imgFiles[i]);
          if (i === 0 && !latest()) return;
          if (currentArticle !== art || root.firstElementChild !== rootSec || (anchor && !root.contains(anchor))) {{
            showToast('文章、版式或配图已变，请重新选择');
            return;
          }}
          pushFmtHistory();
          if (i === 0 && replaceTarget) {{
            replacePhoto(replaceTarget, info.dataUrl, null, info);
            showToast('已替换配图，请补充图源');
          }} else {{
            const block = buildInsertedImageBlock(info);
            insertBodyPhoto(rootSec, block, anchor, nextPos);
            anchor = block;
            nextPos = 'after';
            showToast(imgFiles.length > 1 ? `已插入第 ${{i + 1}}/${{imgFiles.length}} 张配图` : '已在此位置插入配图，请补充图源');
          }}
          persistCurrentEdit();
          refreshSideImageList();
          refreshLiveWordCount();
        }} catch (err) {{
          if (i === 0 && !latest()) return;
          showToast('图片处理失败：' + (err.message || err));
        }}
      }}
    }}

    const detailOverlay = document.getElementById('detail-overlay');
    const detailContentEl = document.getElementById('detail-content');
    const dropBanner = document.getElementById('drop-banner');
    const dropInsertLine = document.getElementById('drop-insert-line');
    const sideDropZone = document.getElementById('side-drop-zone');
    let lastDropPlan = null;

    function clearDropVisuals() {{
      detailContentEl.classList.remove('drop-active');
      dropBanner.classList.remove('show');
      dropInsertLine.style.display = 'none';
      if (sideDropZone) sideDropZone.classList.remove('active');
      document.querySelectorAll('.hl-img-drop-target').forEach(n => n.classList.remove('hl-img-drop-target'));
      document.querySelectorAll('.hl-card-drop-target').forEach(n => n.classList.remove('hl-card-drop-target'));
      lastDropPlan = null;
    }}

    function resolveDropPlacement(clientX, clientY, rawTarget) {{
      const rootSec = detailContentEl.firstElementChild;
      if (!rootSec) return null;
      const validImgs = getReplaceableImages(detailContentEl);
      const endStart = firstEnding(rootSec);
      const isInLockedEnding = node => {{
        if (!node) return false;
        if (node.closest?.('[data-hl-ui-locked]') && (!node.closest('[data-hl-sec]') || node.closest('[data-hl-ending]'))) return true;
        if (!endStart) return false;
        for (let e = endStart; e; e = e.nextElementSibling) {{
          if (e === node || e.contains(node)) return true;
        }}
        return false;
      }};
      let el = rawTarget;
      if ((!el || !detailContentEl.contains(el)) && typeof clientX === 'number' && typeof clientY === 'number') {{
        const hit = document.elementFromPoint(clientX, clientY);
        if (hit && detailContentEl.contains(hit)) el = hit;
      }}
      // Never target inside the fixed 8-piece ending; clamp cleanly right BEFORE it.
      if (el && isInLockedEnding(el)) {{
        const er = endStart ? endStart.getBoundingClientRect() : detailContentEl.getBoundingClientRect();
        return {{ mode: 'append', target: null, pos: 'after', rect: er }};
      }}
      // If dropped onto the floating image action bar, target the active hovered photo
      if (rawTarget && rawTarget.closest && rawTarget.closest('#img-action-bar') && activeHoverImg && validImgs.includes(activeHoverImg)) {{
        return {{ mode: 'replace', target: activeHoverImg, pos: 'after', rect: activeHoverImg.getBoundingClientRect() }};
      }}
      if (el && detailContentEl.contains(el)) {{
        const wrap = el.closest('[data-hl-img-wrap]');
        const img = (el.tagName === 'IMG' ? el : wrap?.querySelector('img'));
        if (img && validImgs.includes(img)) {{
          const r = img.getBoundingClientRect();
          const ratio = r.height > 0 ? (clientY - r.top) / r.height : 0.5;
          if (ratio >= 0.15 && ratio <= 0.85) {{
            return {{ mode: 'replace', target: img, pos: 'after', rect: r }};
          }}
          const wEl = wrap || img;
          const wr = wEl.getBoundingClientRect();
          return {{ mode: 'insert', target: wEl, pos: ratio < 0.15 ? 'before' : 'after', rect: wr }};
        }}
        let lineEl = el.closest('p, li, blockquote, pre, h1, h2, h3, h4, h5, h6, [data-hl-img-wrap], table');
        if (lineEl && (lineEl.closest('[data-hl-ui-locked]') || isInLockedEnding(lineEl))) lineEl = null;
        if (!lineEl || !detailContentEl.contains(lineEl)) {{
          // Pick vertically closest editable line/block inside #detail-content (excluding locked badges/ending)
          const cands = Array.from(rootSec.querySelectorAll('p, li, [data-hl-img-wrap], table'))
            .filter(n => n.offsetHeight > 0 && !n.closest('[data-hl-ui-locked]') && !isInLockedEnding(n));
          let best = null, bestDist = Infinity;
          for (const n of cands) {{
            const r = n.getBoundingClientRect();
            const dist = clientY < r.top ? (r.top - clientY) : (clientY > r.bottom ? (clientY - r.bottom) : 0);
            if (dist < bestDist) {{ bestDist = dist; best = n; }}
          }}
          lineEl = best;
        }}
        if (lineEl) {{
          const r = lineEl.getBoundingClientRect();
          const pos = clientY < (r.top + r.height * 0.35) ? 'before' : 'after';
          return {{ mode: 'insert', target: lineEl, pos, rect: r }};
        }}
      }}
      // Fallback: active caret line if user was editing, otherwise append before ending
      const sel = window.getSelection();
      const caretNode = (sel && sel.rangeCount && detailContentEl.contains(sel.getRangeAt(0).commonAncestorContainer))
        ? sel.getRangeAt(0).commonAncestorContainer
        : (lastRange && detailContentEl.contains(lastRange.commonAncestorContainer) ? lastRange.commonAncestorContainer : null);
      const caretEl = caretNode ? (caretNode.nodeType === 1 ? caretNode : caretNode.parentElement)?.closest('p, li, [data-hl-img-wrap], table') : null;
      if (caretEl && detailContentEl.contains(caretEl) && !caretEl.closest('[data-hl-ui-locked]') && !isInLockedEnding(caretEl)) {{
        return {{ mode: 'insert', target: caretEl, pos: 'after', rect: caretEl.getBoundingClientRect() }};
      }}
      return {{ mode: 'append', target: null, pos: 'after', rect: detailContentEl.getBoundingClientRect() }};
    }}

    function showDropVisuals(plan, overSideZone = false) {{
      document.querySelectorAll('.hl-img-drop-target').forEach(n => n.classList.remove('hl-img-drop-target'));
      detailContentEl.classList.add('drop-active');
      if (sideDropZone) sideDropZone.classList.toggle('active', !!overSideZone);
      if (plan && plan.mode === 'replace' && plan.target) {{
        plan.target.classList.add('hl-img-drop-target');
        dropInsertLine.style.display = 'none';
        dropBanner.textContent = '松开直接替换这张配图（拖到上下边缘可紧邻插新图）';
      }} else if (plan && plan.mode === 'insert' && plan.rect) {{
        const frameRect = detailContentEl.getBoundingClientRect();
        const lineY = plan.pos === 'before' ? plan.rect.top : plan.rect.bottom;
        const left = Math.max(frameRect.left + 8, plan.rect.left);
        const width = Math.max(120, Math.min(frameRect.right - left - 8, plan.rect.width));
        dropInsertLine.style.left = left + 'px';
        dropInsertLine.style.top = Math.max(60, Math.min(window.innerHeight - 16, lineY - 1)) + 'px';
        dropInsertLine.style.width = width + 'px';
        dropInsertLine.style.display = 'block';
        dropBanner.textContent = '松开即可在金线位置插入新配图（任意行均可插）';
      }} else {{
        dropInsertLine.style.display = 'none';
        dropBanner.textContent = '松开即可插入新配图（拖到正文任意一行可精准定位）';
      }}
      dropBanner.classList.add('show');
    }}

    function applyDroppedUrl(url, plan) {{
      if (!url || !currentArticle) return;
      const rootSec = detailContentEl.firstElementChild;
      if (!rootSec) return;
      const lookup = key => (STUDIO.freeGallery || []).find(item => item.url === key)?.caption;
      const credit = lookup(url) || null;
      if (plan && plan.mode === 'replace' && plan.target) {{
        loadPhotoUrl(url, validUrl => {{
          pushFmtHistory();
          replacePhoto(plan.target, validUrl, credit);
          persistCurrentEdit();
          refreshSideImageList();
          showToast(credit ? '已拖入替换配图和图源' : '已拖入替换配图，请补充图源');
        }}, plan.target);
      }} else {{
        loadPhotoUrl(url, validUrl => {{
          pushFmtHistory();
          const block = buildInsertedImageBlock({{ dataUrl: validUrl }}, credit);
          insertBodyPhoto(rootSec, block, plan?.target || null, plan?.pos || 'after');
          persistCurrentEdit();
          refreshSideImageList();
          refreshLiveWordCount();
          showToast(credit ? '已拖入插图并匹配图源' : '已在此位置拖入插图，请补充图源');
        }}, null);
      }}
    }}

{article_builder.ARTICLE_TEXT_JS}
    detailContentEl.addEventListener('beforeinput', e => {{
      const sel = window.getSelection();
      // A Backspace or Delete may target an adjacent fixed block even at a collapsed caret.
      const ranges = sel?.rangeCount ? [sel.getRangeAt(0)] : [];
      const isCollapsedEnter = (e.inputType === 'insertParagraph' || e.inputType === 'insertLineBreak') &&
        ranges.length === 1 && ranges[0].collapsed;
      if (!isCollapsedEnter) {{
        for (const target of e.getTargetRanges?.() || []) {{
          const affected = document.createRange();
          affected.setStart(target.startContainer, target.startOffset);
          affected.setEnd(target.endContainer, target.endOffset);
          ranges.push(affected);
        }}
      }}
      if (!isCollapsedEnter && ranges.some(crossesFixedBlock)) {{
        e.preventDefault();
        showToast('选区包含固定片头、角标或片尾，请只选正文');
      }} else {{
        keepArticleLine(e);
      }}
    }});

    // Global guard: prevent browser from accidentally navigating away when dropping any file
    window.addEventListener('dragover', e => {{
      if (!hasDraggableImagePayload(e.dataTransfer)) return;
      e.preventDefault();
      if (!detailOverlay.classList.contains('open')) {{
        const card = e.target && e.target.closest ? e.target.closest('.card[data-id]') : null;
        document.querySelectorAll('.hl-card-drop-target').forEach(n => {{ if (n !== card) n.classList.remove('hl-card-drop-target'); }});
        if (card) {{
          card.classList.add('hl-card-drop-target');
          dropBanner.textContent = '松开直接替换这篇的封面图';
          dropBanner.classList.add('show');
        }} else {{
          dropBanner.classList.remove('show');
        }}
      }}
    }});
    window.addEventListener('dragleave', e => {{
      if (!e.relatedTarget) clearDropVisuals();
    }});
    window.addEventListener('drop', async e => {{
      if (!hasDraggableImagePayload(e.dataTransfer)) return;
      if (detailOverlay.classList.contains('open')) return; // handled by detailOverlay
      e.preventDefault();
      const card = e.target && e.target.closest ? e.target.closest('.card[data-id]') : null;
      clearDropVisuals();
      if (!card) return;
      const files = extractDroppedFiles(e.dataTransfer);
      const artId = card.getAttribute('data-id');
      if (files.length && artId) {{
        try {{
          pendingGridArtId = artId;
          const info = await compressImageFile(files[0]);
          if (applyGridCoverSwap(info.dataUrl)) showToast('已拖入替换文章封面图');
        }} catch (_) {{
          showToast('封面图片读取失败');
        }}
      }}
    }});

    detailOverlay.addEventListener('dragover', e => {{
      if (!hasDraggableImagePayload(e.dataTransfer)) return;
      e.preventDefault();
      e.stopPropagation();
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
      const overSide = !!(e.target && e.target.closest && e.target.closest('#side-drop-zone'));
      lastDropPlan = resolveDropPlacement(e.clientX, e.clientY, e.target);
      showDropVisuals(lastDropPlan, overSide);
    }});
    detailOverlay.addEventListener('dragleave', e => {{
      if (e.target === detailOverlay || !detailOverlay.contains(e.relatedTarget)) {{
        clearDropVisuals();
      }}
    }});
    detailOverlay.addEventListener('drop', e => {{
      if (!hasDraggableImagePayload(e.dataTransfer)) return;
      e.preventDefault();
      e.stopPropagation();
      const plan = resolveDropPlacement(e.clientX, e.clientY, e.target) || lastDropPlan;
      clearDropVisuals();
      const files = extractDroppedFiles(e.dataTransfer);
      if (files.length) {{
        if (plan && plan.mode === 'replace' && plan.target) {{
          handleImageFiles(files, plan.target, 'replace', 'after');
        }} else {{
          handleImageFiles(files, plan?.target || null, 'insert', plan?.pos || 'after');
        }}
        return;
      }}
      const extUrl = extractDroppedImageUrl(e.dataTransfer);
      if (extUrl) {{
        applyDroppedUrl(extUrl, plan);
        return;
      }}
      showToast('未识别到图片文件，请从桌面/文件夹直接拖入 JPG/PNG/WebP 图片');
    }});
    document.getElementById('img-file-input').addEventListener('change', e => {{
      if (e.target.files && e.target.files.length) {{
        handleImageFiles(e.target.files, pendingImgTarget, pendingImgMode);
        e.target.value = '';
      }}
    }});
    document.getElementById('cover-only-input').addEventListener('change', async e => {{
      if (e.target.files && e.target.files[0] && pendingGridArtId) {{
        try {{
          const targetId = pendingGridArtId;
          const ticket = ++photoRequest;
          const info = await compressImageFile(e.target.files[0]);
          if (ticket === photoRequest && targetId === pendingGridArtId && applyGridCoverSwap(info.dataUrl)) closeGalleryModal();
        }} catch (err) {{
          showToast('封面图片读取失败');
        }}
        e.target.value = '';
      }}
    }});
    document.addEventListener('paste', e => {{
      if (!detailOverlay.classList.contains('open') || !currentArticle) return;
      if (document.querySelector('.modal-backdrop.open') || e.target.closest('input,textarea,select,#detail-title')) return;
      const items = Array.from((e.clipboardData && e.clipboardData.items) || []);
      const imgItem = items.find(it => it.type && it.type.startsWith('image/'));
      if (!imgItem) {{
        // Accept pasted text using the article's typography, as in single-article previews.
        // Never import a source page's fixed widths, controls or duplicate locked sections.
        if (!detailContentEl.isContentEditable || !detailContentEl.contains(e.target) || !e.clipboardData) return;
        e.preventDefault();
        const sel = window.getSelection();
        const range = sel?.rangeCount ? sel.getRangeAt(0) : null;
        if (!range || !detailContentEl.contains(range.commonAncestorContainer) || crossesFixedBlock(range)) {{
          showToast('请先选中可编辑的正文，避开片头、角标和片尾');
          return;
        }}
        const text = e.clipboardData.getData('text/plain');
        if (!text) return showToast('未找到可粘贴的文字；插图请使用换图或加图');
        pushFmtHistory();
        if (!insertArticleText(text)) {{
          showToast('粘贴失败，请先选中可编辑正文');
        }}
        return;
      }}
      const file = imgItem.getAsFile();
      if (!file) return;
      e.preventDefault();
      if (imgActionBar.style.display === 'flex' && activeHoverImg) {{
        handleImageFiles([file], activeHoverImg, 'replace');
      }} else {{
        const sel = window.getSelection();
        const caretNode = (sel && sel.rangeCount && detailContentEl.contains(sel.getRangeAt(0).commonAncestorContainer))
          ? sel.getRangeAt(0).commonAncestorContainer : null;
        const caretEl = caretNode ? (caretNode.nodeType === 1 ? caretNode : caretNode.parentElement)?.closest('p, li, [data-hl-img-wrap], table') : null;
        handleImageFiles([file], caretEl, caretEl ? 'insert' : 'append', 'after');
      }}
    }});
    document.getElementById('detail-content').addEventListener('input', () => {{
      if (!currentArticle || document.getElementById('detail-content').getAttribute('contenteditable') !== 'true') return;
      cancelPendingSave();
      if (!saveFailed) updateDraftStatus(false, '正在保存');
      // One timer per edit session; a stale callback cannot write the next article.
      const pending = setTimeout(() => {{
        if (saveTimer === pending) persistCurrentEdit();
      }}, 350);
      saveTimer = pending;
    }});
    window.addEventListener('beforeunload', e => {{
      if (currentArticle && (saveTimer !== null || saveFailed) && !persistCurrentEdit()) {{
        e.preventDefault();
        e.returnValue = '';
      }}
    }});
    window.addEventListener('pagehide', () => {{
      if (currentArticle && saveTimer !== null) persistCurrentEdit();
    }});
    document.getElementById('detail-content').addEventListener('keydown', e => {{
      if (e.isComposing || !currentArticle ||
          e.currentTarget.getAttribute('contenteditable') !== 'true') return;
      if (handleSmartEnterKey(e, detailContentEl)) {{
        const sel = window.getSelection();
        const blk = sel?.rangeCount ? topBlockOf(sel.getRangeAt(0).startContainer, detailContentEl) : null;
        if (isEditableInsertBlock(blk)) setActiveEditBlock(blk);
        pushFmtHistory();
        return;
      }}
      if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
      const key = e.key.toLowerCase();
      if (key === 'z' || key === 'y') {{
        e.preventDefault();
        execFmt(key === 'y' || e.shiftKey ? 'redo' : 'undo');
      }} else if (key === 'b' || key === 'i' || key === 'u') {{
        e.preventDefault();
        execFmt(key === 'b' ? 'bold' : (key === 'i' ? 'italic' : 'underline'));
      }}
    }});
    document.addEventListener('keydown', e => {{
      if (e.key === 'Escape') {{
        if (document.getElementById('gallery-modal').classList.contains('open')) closeGalleryModal();
        else if (document.getElementById('title-modal').classList.contains('open')) closeTitleEditModal();
        else if (document.getElementById('spec-modal').classList.contains('open')) closeSpec();
        else if (document.getElementById('source-modal').classList.contains('open')) closeSourceModal();
        else if (document.getElementById('backup-modal').classList.contains('open')) closeBackupModal();
        else if (document.getElementById('qr-modal').classList.contains('open')) closeQrModal();
        else if (document.getElementById('fmt-bar').classList.contains('open') &&
            document.getElementById('fmt-toggle').offsetWidth &&
            document.getElementById('fmt-toggle').getAttribute('aria-expanded') === 'true') {{
          const inPanel = document.getElementById('fmt-panel').contains(document.activeElement);
          setCompactFmt(false);
          if (inPanel) document.getElementById('fmt-toggle').focus({{preventScroll: true}});
        }} else if (document.getElementById('detail-overlay').classList.contains('open')) closeDetail();
      }}
    }});

    // ===== Rich-text Inline Formatting & Real-time Selection Inspector =====
    let lastRange = null;
    let fmtHistory = [];
    let fmtHistIdx = -1;
    window.__hlBeforeSmartEdit = () => {{ pushFmtHistory(); }};
    function resetFmtHistory(initialHtml) {{
      lastRange = null;
      fmtHistory = [initialHtml];
      fmtHistIdx = 0;
    }}

    function pushFmtHistory(snap = getCleanDetailHtml()) {{
      if (!currentArticle) return;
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

    function setCompactFmt(expanded) {{
      document.getElementById('fmt-bar').dataset.expanded = String(expanded);
      document.getElementById('fmt-toggle').setAttribute('aria-expanded', String(expanded));
      syncFmtBarTop();
    }}

    function toggleCompactFmt() {{
      saveSelectionIfInside();
      const expanded = document.getElementById('fmt-toggle').getAttribute('aria-expanded') === 'true';
      setCompactFmt(!expanded);
      if (!expanded) syncFmtInspector();
    }}

    function syncFmtBarTop() {{
      const bar = document.querySelector('.detail-bar');
      const fmt = document.getElementById('fmt-bar');
      const sticky = getComputedStyle(bar).position === 'sticky';
      const top = sticky ? bar.offsetHeight : 0;
      fmt.style.top = top + 'px';
      const panel = document.getElementById('fmt-panel');
      const panelHeight = getComputedStyle(panel).position === 'absolute' ? panel.offsetHeight : 0;
      const fmtHeight = getComputedStyle(fmt).position === 'sticky' ? fmt.offsetHeight + panelHeight : 0;
      detailOverlay.style.setProperty('--tools-height', (top + fmtHeight) + 'px');
      if (activeHoverImg) positionImgBar(activeHoverImg);
    }}
    window.addEventListener('resize', syncFmtBarTop);
    if (window.ResizeObserver) {{
      const toolsResize = new ResizeObserver(syncFmtBarTop);
      toolsResize.observe(document.querySelector('.detail-bar'));
      toolsResize.observe(document.getElementById('fmt-bar'));
      toolsResize.observe(document.getElementById('fmt-panel'));
    }}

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

    let lastSelectionInTitle = false;
    let currentUnderlineColor = '#FFCA00';
    let lastUnderlineKind = 'solid';

    function hexToRgba(hexOrRgb, alpha = 0.48) {{
      const hex = rgbToHex(hexOrRgb || '#FFCA00');
      const r = parseInt(hex.slice(1, 3), 16) || 255;
      const g = parseInt(hex.slice(3, 5), 16) || 202;
      const b = parseInt(hex.slice(5, 7), 16) || 0;
      return `rgba(${{r}}, ${{g}}, ${{b}}, ${{alpha}})`;
    }}

    function detectUnderlineInfo(el, root = document.getElementById('detail-content'), block = null) {{
      let walk = el;
      let hasStrike = false;
      let kind = '';
      let colorHex = '';
      while (walk && walk !== root) {{
        const wcs = window.getComputedStyle(walk);
        const wdeco = (wcs.textDecorationLine || wcs.textDecoration || '').toLowerCase();
        if (wdeco.includes('line-through')) hasStrike = true;
        if (!kind) {{
          const bgImg = (walk.style?.backgroundImage || walk.style?.background || wcs.backgroundImage || '').toLowerCase();
          if (walk.dataset?.hlMarker === '1' || bgImg.includes('linear-gradient')) {{
            kind = 'marker';
            const m = bgImg.match(/rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)/i);
            if (m) colorHex = rgbToHex(`rgb(${{m[1]}},${{m[2]}},${{m[3]}})`);
          }} else if (wdeco.includes('underline') || walk.tagName === 'U' || walk.tagName === 'INS') {{
            const ds = (wcs.textDecorationStyle || 'solid').toLowerCase();
            kind = ['wavy', 'dashed', 'dotted', 'double'].includes(ds) ? ds : 'solid';
            colorHex = rgbToHex(wcs.textDecorationColor || wcs.color);
          }} else if (walk.style?.borderBottomStyle && walk.style.borderBottomStyle !== 'none' && parseFloat(walk.style.borderBottomWidth || '0') > 0) {{
            const bs = walk.style.borderBottomStyle.toLowerCase();
            kind = ['dashed', 'dotted', 'double'].includes(bs) ? bs : 'solid';
            colorHex = rgbToHex(walk.style.borderBottomColor || wcs.borderBottomColor || wcs.color);
          }}
        }}
        if (block && walk === block) break;
        walk = walk.parentElement;
      }}
      const labelMap = {{
        solid: '实线下划线',
        wavy: '波浪下划线',
        dashed: '虚线下划线',
        dotted: '点状下划线',
        double: '双下划线',
        marker: '荧光底线',
      }};
      return {{ kind, hasUnderline: !!kind, hasStrike, colorHex, label: labelMap[kind] || '' }};
    }}

    function saveSelectionIfInside() {{
      const root = document.getElementById('detail-content');
      const titleEl = document.getElementById('detail-title');
      const sel = window.getSelection();
      if (!sel || !sel.rangeCount || !root) return;
      const r = sel.getRangeAt(0);
      if (titleEl && titleEl.contains(r.commonAncestorContainer)) {{
        lastSelectionInTitle = !r.collapsed;
        return;
      }}
      if (root.contains(r.commonAncestorContainer)) {{
        lastSelectionInTitle = false;
        lastRange = r.cloneRange();
      }}
    }}

    function warnIfTitleSelection() {{
      const titleEl = document.getElementById('detail-title');
      const sel = window.getSelection();
      const inTitleNow = !!(sel && sel.rangeCount && !sel.getRangeAt(0).collapsed && titleEl && titleEl.contains(sel.getRangeAt(0).commonAncestorContainer));
      if (inTitleNow || lastSelectionInTitle) {{
        showToast('顶部主标题对应公众号后台纯文本标题框（直接自由打字即可）；加颜色或下划线请选中下方正文或小标题');
        return true;
      }}
      return false;
    }}

    function restoreSelection() {{
      const root = document.getElementById('detail-content');
      if (!lastRange || !root || !root.contains(lastRange.commonAncestorContainer) || crossesFixedBlock(lastRange)) return null;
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
      const root = document.getElementById('detail-content');
      let el = getActiveElement();
      if (!el || el === root || !root.contains(el)) {{
        el = activeInsertBlock?.querySelector('p:not([data-hl-cap])')
          || root?.querySelector('[data-hl-p] p, p:not([data-hl-cap])')
          || null;
      }}
      if (!el) return;
      const cs = window.getComputedStyle(el);
      const block = findClosestBlock(el) || el;
      const bcs = window.getComputedStyle(block);

      const fontLabel = friendlyFontName(cs.fontFamily);
      const fontSize = Math.round(parseFloat(cs.fontSize) || 16) + 'px';
      const weight = parseInt(cs.fontWeight, 10) || 400;
      const isBold = weight >= 600;
      const isItalic = cs.fontStyle === 'italic';
      const ulInfo = detectUnderlineInfo(el, root, block);
      const hasUnderline = ulInfo.hasUnderline;
      const hasStrike = ulInfo.hasStrike;
      const ulLabel = ulInfo.label;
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
      ['solid', 'wavy', 'dashed', 'dotted', 'double', 'marker'].forEach(k => {{
        const ub = document.getElementById('btn-ul-' + k);
        if (ub) ub.classList.toggle('active', ulInfo.kind === k);
      }});
      const activeUlHex = (ulInfo.colorHex || currentUnderlineColor || '#ffca00').toUpperCase();
      document.querySelectorAll('#fmt-bar [data-ul-ink]').forEach(btn => {{
        btn.setAttribute('aria-pressed', String(btn.dataset.ulInk === activeUlHex));
      }});
      const ulPick = document.getElementById('fmt-ul-pick');
      if (ulPick && /^#[0-9A-F]{{6}}$/i.test(activeUlHex)) ulPick.value = activeUlHex.toLowerCase();
      ['left','center','right','justify'].forEach(a => {{
        const btn = document.getElementById('btn-align-' + a);
        if (btn) btn.classList.toggle('active', align === a || (a === 'left' && align === 'start'));
      }});

      // Sync dropdowns and the two article ink swatches.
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
      document.querySelectorAll('#fmt-bar [data-ink]').forEach(btn => {{
        btn.setAttribute('aria-pressed', String(btn.dataset.ink === hex.toUpperCase()));
      }});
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
        const selStats = computeBodyWordStats(selObj.getRangeAt(0).cloneContents());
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

    // Work on individual text runs: extracting the whole selection can split paragraphs,
    // duplicate table cells and wrap block elements in an invalid inline span.
    function styleTextRuns(range, styles) {{
      const common = range.commonAncestorContainer;
      const walker = document.createTreeWalker(common, NodeFilter.SHOW_TEXT);
      const runs = [];
      for (let node = common; node; node = walker.nextNode()) {{
        if (node.nodeType !== Node.TEXT_NODE || !range.intersectsNode(node)) continue;
        const start = node === range.startContainer ? range.startOffset : 0;
        const end = node === range.endContainer ? range.endOffset : node.length;
        if (!node.data.slice(start, end).trim()) continue;
        const run = document.createRange();
        run.setStart(node, start);
        run.setEnd(node, end);
        runs.push(run);
      }}
      if (!runs.length) return null;
      const spans = runs.map(run => {{
        let span = findExactWrapperSpan(run);
        if (!span) {{
          span = document.createElement('span');
          run.surroundContents(span);
        }}
        Object.assign(span.style, styles, {{boxSizing: 'border-box'}});
        return span;
      }});
      const selected = document.createRange();
      selected.setStart(spans[0], 0);
      const last = spans[spans.length - 1];
      selected.setEnd(last, last.childNodes.length);
      return selected;
    }}

    function applySpanStyle(styleMap, opts = {{}}) {{
      if ('color' in styleMap) {{
        const ink = String(styleMap.color).trim();
        if (!/^#[0-9a-f]{{6}}$/i.test(ink) && !/^rgb/i.test(ink)) {{
          showToast('无效的颜色值');
          return;
        }}
        styleMap.color = ink;
      }}
      ensureEditActive();
      const range = restoreSelection();
      if (!range || range.collapsed) {{
        if (!warnIfTitleSelection()) showToast('请先用鼠标选中要修改的文字');
        return;
      }}
      const root = document.getElementById('detail-content');
      if (!opts.skipHistory) pushFmtHistory();
      let selected;
      const existing = findExactWrapperSpan(range);
      if (existing && !existing.querySelector('img, p, section, table, div')) {{
        stripStyleKeysFromTree(existing, Object.keys(styleMap));
        Object.assign(existing.style, styleMap, {{boxSizing: 'border-box'}});
        selected = document.createRange();
        selected.selectNodeContents(existing);
      }} else {{
        selected = styleTextRuns(range, styleMap);
      }}
      if (!selected) {{
        showToast('请只选中要修改的正文文字');
        return false;
      }}
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(selected);
      lastRange = selected.cloneRange();
      const saved = persistCurrentEdit();
      syncFmtInspector();
      return saved;
    }}

    function clearStyleProp(keys) {{
      ensureEditActive();
      const range = restoreSelection();
      if (!range || range.collapsed) {{
        if (!warnIfTitleSelection()) showToast('请先用鼠标选中要修改的文字');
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
        const saved = persistCurrentEdit();
        syncFmtInspector();
        return saved;
      }}
      const map = {{}};
      keys.forEach(k => {{ map[k] = 'inherit'; }});
      return applySpanStyle(map, {{ skipHistory: true }});
    }}

    const BLOCK_TAGS_SET = new Set(['P','SECTION','DIV','TABLE','THEAD','TBODY','TFOOT','TR','TD','TH','UL','OL','LI','H1','H2','H3','H4','H5','H6','BLOCKQUOTE','PRE']);

    function hasInlineUnderlineOnEl(el) {{
      if (!el || el.nodeType !== 1 || BLOCK_TAGS_SET.has(el.tagName)) return false;
      if (el.tagName === 'U' || el.tagName === 'INS') return true;
      const s = el.style;
      if (!s) return false;
      if ((s.textDecorationLine || '').toLowerCase().includes('underline')) return true;
      if ((s.textDecoration || '').toLowerCase().includes('underline')) return true;
      if (s.borderBottomStyle && s.borderBottomStyle !== 'none' && parseFloat(s.borderBottomWidth || '1') > 0) return true;
      if (el.dataset?.hlMarker === '1' || (s.backgroundImage || '').toLowerCase().includes('linear-gradient')) return true;
      return false;
    }}

    function stripUnderlinePropsOnEl(el) {{
      if (!el || !el.style) return;
      const s = el.style;
      const keepStrike = (s.textDecorationLine || s.textDecoration || '').toLowerCase().includes('line-through');
      s.textDecoration = '';
      s.textDecorationLine = keepStrike ? 'line-through' : '';
      s.textDecorationStyle = '';
      s.textDecorationColor = '';
      s.textDecorationThickness = '';
      s.textUnderlineOffset = '';
      s.borderBottom = '';
      if (el.dataset?.hlMarker === '1' || (s.backgroundImage || '').toLowerCase().includes('linear-gradient')) {{
        s.backgroundImage = '';
        s.backgroundRepeat = '';
        delete el.dataset.hlMarker;
      }}
    }}

    function cloneInlineShell(orig, stripUl) {{
      const isU = orig.tagName === 'U' || orig.tagName === 'INS';
      const el = document.createElement(isU ? 'span' : orig.tagName.toLowerCase());
      Array.from(orig.attributes).forEach(attr => {{
        if (stripUl && attr.name === 'data-hl-marker') return;
        el.setAttribute(attr.name, attr.value);
      }});
      if (isU && !stripUl && !(el.style.textDecorationLine || '').includes('underline')) {{
        el.style.textDecorationLine = 'underline';
      }}
      if (stripUl) stripUnderlinePropsOnEl(el);
      return el;
    }}

    function cleanUnderlinesInsideTree(container) {{
      if (!container) return;
      Array.from(container.querySelectorAll('u, ins')).forEach(u => {{
        const sp = cloneInlineShell(u, true);
        if (u.parentNode) u.parentNode.insertBefore(sp, u);
        while (u.firstChild) sp.appendChild(u.firstChild);
        u.remove();
      }});
      container.querySelectorAll('*').forEach(node => stripUnderlinePropsOnEl(node));
    }}

    function isolateRangeFromAncestorUnderlines(range) {{
      const root = document.getElementById('detail-content');
      if (!range || range.collapsed || !root) return range;
      // Collect top-most inline elements with underline/marker intersecting range
      const candidates = Array.from(root.querySelectorAll('u, ins, span, strong, b, em, i, a, font'))
        .filter(el => hasInlineUnderlineOnEl(el) && !el.querySelector('p, section, div, table, ul, ol, li, img') && range.intersectsNode(el));
      const topMost = candidates.filter(el => !candidates.some(other => other !== el && other.contains(el)));
      let workRange = range.cloneRange();
      for (const anc of topMost) {{
        if (!root.contains(anc) || !workRange.intersectsNode(anc)) continue;
        const ancRange = document.createRange();
        ancRange.selectNodeContents(anc);
        const startsInside = workRange.compareBoundaryPoints(Range.START_TO_START, ancRange) > 0;
        const endsInside = workRange.compareBoundaryPoints(Range.END_TO_END, ancRange) < 0;
        if (!startsInside && !endsInside) {{
          // Whole anc is covered by selection
          if (anc.tagName === 'U' || anc.tagName === 'INS') {{
            const sc = workRange.startContainer, so = workRange.startOffset;
            const ec = workRange.endContainer, eo = workRange.endOffset;
            const sp = cloneInlineShell(anc, true);
            if (anc.parentNode) anc.parentNode.insertBefore(sp, anc);
            while (anc.firstChild) sp.appendChild(anc.firstChild);
            anc.remove();
            cleanUnderlinesInsideTree(sp);
            workRange.setStart(sc === anc ? sp : sc, so);
            workRange.setEnd(ec === anc ? sp : ec, eo);
          }} else {{
            stripUnderlinePropsOnEl(anc);
            cleanUnderlinesInsideTree(anc);
          }}
          continue;
        }}
        // Partial overlap: split anc into [beforeEl?][midEl][afterEl?] so unselected text keeps its underline
        const startMark = workRange.cloneRange();
        startMark.collapse(true);
        let afterFrag = null;
        if (endsInside) {{
          const rAfter = document.createRange();
          rAfter.setStart(workRange.endContainer, workRange.endOffset);
          rAfter.setEnd(anc, anc.childNodes.length);
          afterFrag = rAfter.extractContents();
        }}
        const rMid = document.createRange();
        if (startsInside) rMid.setStart(startMark.startContainer, startMark.startOffset);
        else rMid.setStart(anc, 0);
        rMid.setEnd(anc, anc.childNodes.length);
        const midFrag = rMid.extractContents();

        const parent = anc.parentNode;
        if (!parent) continue;
        if (anc.textContent.length > 0 || anc.childNodes.length > 0) {{
          const hasBefore = Array.from(anc.childNodes).some(n => (n.textContent || '').length > 0 || n.nodeType === 1);
          if (hasBefore) {{
            const beforeEl = cloneInlineShell(anc, false);
            while (anc.firstChild) beforeEl.appendChild(anc.firstChild);
            parent.insertBefore(beforeEl, anc);
          }}
        }}
        const midEl = cloneInlineShell(anc, true);
        midEl.appendChild(midFrag);
        cleanUnderlinesInsideTree(midEl);
        parent.insertBefore(midEl, anc);
        if (afterFrag && Array.from(afterFrag.childNodes).some(n => (n.textContent || '').length > 0 || n.nodeType === 1)) {{
          const afterEl = cloneInlineShell(anc, false);
          afterEl.appendChild(afterFrag);
          parent.insertBefore(afterEl, anc);
        }}
        anc.remove();
        if (startsInside) workRange.setStart(midEl, 0);
        if (endsInside) workRange.setEnd(midEl, midEl.childNodes.length);
      }}
      const sel = window.getSelection();
      if (sel) {{
        sel.removeAllRanges();
        sel.addRange(workRange);
      }}
      lastRange = workRange.cloneRange();
      return workRange;
    }}

    function buildUnderlineStyleMap(kind, hexColor) {{
      const col = hexColor || currentUnderlineColor || '#FFCA00';
      if (kind === 'marker') {{
        return {{
          backgroundImage: `linear-gradient(transparent 58%, ${{hexToRgba(col, 0.48)}} 58%)`,
          backgroundRepeat: 'no-repeat',
          padding: '0 2px',
          borderRadius: '2px',
        }};
      }}
      const thickness = kind === 'dotted' ? '2.5px' : (kind === 'double' ? '1.5px' : '2px');
      return {{
        textDecorationLine: 'underline',
        textDecorationStyle: kind,
        textDecorationColor: col,
        textDecorationThickness: thickness,
        textUnderlineOffset: '3px',
      }};
    }}

    function applyUnderlineStyle(kind, colorOverride) {{
      ensureEditActive();
      const rawRange = restoreSelection();
      if (!rawRange || rawRange.collapsed) {{
        if (!warnIfTitleSelection()) showToast('请先用鼠标选中要加/改下划线的文字');
        return false;
      }}
      const col = colorOverride || currentUnderlineColor || '#FFCA00';
      pushFmtHistory();
      const cleanRange = isolateRangeFromAncestorUnderlines(rawRange);
      if (kind === 'none') {{
        pushFmtHistory();
        const saved = persistCurrentEdit();
        syncFmtInspector();
        if (saved) showToast('已取消选中文字的下划线');
        return saved;
      }}
      lastUnderlineKind = kind;
      const styleMap = buildUnderlineStyleMap(kind, col);
      let selected;
      const existing = findExactWrapperSpan(cleanRange);
      if (existing && !existing.querySelector('img, p, section, table, div')) {{
        stripUnderlinePropsOnEl(existing);
        cleanUnderlinesInsideTree(existing);
        Object.assign(existing.style, styleMap, {{ boxSizing: 'border-box' }});
        if (kind === 'marker') existing.setAttribute('data-hl-marker', '1');
        selected = document.createRange();
        selected.selectNodeContents(existing);
      }} else {{
        selected = styleTextRuns(cleanRange, styleMap);
        if (selected && kind === 'marker') {{
          const root = document.getElementById('detail-content');
          root.querySelectorAll('span').forEach(sp => {{
            if (selected.intersectsNode(sp) && (sp.style.backgroundImage || '').includes('linear-gradient')) {{
              sp.setAttribute('data-hl-marker', '1');
            }}
          }});
        }}
      }}
      if (!selected) {{
        showToast('请只选中要修改的正文文字');
        return false;
      }}
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(selected);
      lastRange = selected.cloneRange();
      pushFmtHistory();
      const saved = persistCurrentEdit();
      syncFmtInspector();
      const names = {{
        solid: '实线下划线',
        wavy: '波浪下划线',
        dashed: '虚线下划线',
        dotted: '点状下划线',
        double: '双实线下划线',
        marker: '半高荧光底线',
      }};
      if (saved) showToast(`已套用：${{names[kind] || '下划线'}}`);
      return saved;
    }}

    function setUnderlineColor(hex, fromPicker = false) {{
      if (!hex) return;
      currentUnderlineColor = hex.toUpperCase();
      document.querySelectorAll('#fmt-bar [data-ul-ink]').forEach(btn => {{
        btn.setAttribute('aria-pressed', String(btn.dataset.ulInk === currentUnderlineColor));
      }});
      const ulPick = document.getElementById('fmt-ul-pick');
      if (ulPick && !fromPicker) ulPick.value = currentUnderlineColor.toLowerCase();
      const root = document.getElementById('detail-content');
      const r = (lastRange && root && root.contains(lastRange.commonAncestorContainer) && !lastRange.collapsed) ? lastRange : null;
      if (r) {{
        const el = getActiveElement();
        const block = el ? (findClosestBlock(el) || el) : null;
        const info = el ? detectUnderlineInfo(el, root, block) : {{ kind: '' }};
        const targetKind = info.kind || lastUnderlineKind || 'solid';
        applyUnderlineStyle(targetKind, currentUnderlineColor);
      }} else if (!fromPicker) {{
        showToast(`下划线颜色已设为 ${{currentUnderlineColor}}（选中文字点实线/波浪线即可应用）`);
      }}
    }}

    function execFmt(cmd) {{
      ensureEditActive();
      const root = document.getElementById('detail-content');
      if (cmd === 'undo' || cmd === 'redo') {{
        // Capture even the last few keystrokes; never mix browser-wide and per-article history.
        pushFmtHistory();
        const next = fmtHistIdx + (cmd === 'undo' ? -1 : 1);
        if (next < 0 || next >= fmtHistory.length) {{
          showToast(cmd === 'undo' ? '没有可撤销的修改' : '没有可重做的修改');
          return;
        }}
        hideImgActionBar();
        const cards = Array.from(root.querySelectorAll('[data-hl-card="1"]'));
        const selected = cards.indexOf(selectedCardEl);
        fmtHistIdx = next;
        root.innerHTML = fmtHistory[next];
        lockFixedBlocks(root);
        lastRange = null;
        selectedCardEl = root.querySelectorAll('[data-hl-card="1"]')[selected] || null;
        if (selectedCardEl) selectedCardEl.classList.add('hl-card-selected');
        renderThemeAndCardControls();
        if (persistCurrentEdit()) showToast(cmd === 'undo' ? '已撤销上一步' : '已重做');
        refreshSideImageList();
        refreshLiveWordCount();
        return;
      }}
      const r = restoreSelection();
      if (!r || r.collapsed) {{
        if (!warnIfTitleSelection()) showToast('请先用鼠标选中要修改的文字');
        return;
      }}
      if (cmd === 'underline') {{
        const el = getActiveElement();
        const block = el ? (findClosestBlock(el) || el) : null;
        const info = el ? detectUnderlineInfo(el, root, block) : {{ hasUnderline: false }};
        applyUnderlineStyle(info.hasUnderline ? 'none' : 'solid');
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
        if (!clearStyleProp(['fontFamily'])) return;
        showToast('已恢复默认无衬线字体');
      }} else {{
        if (!applySpanStyle({{ fontFamily: val }})) return;
        showToast('已应用所选字体');
      }}
    }}

    function applySize(val) {{
      if (!val) return;
      if (!applySpanStyle({{ fontSize: val }})) return;
      showToast('已设为 ' + val);
    }}

    function applyColor(hex) {{
      applySpanStyle({{ color: hex }});
    }}

    function applyBg(val) {{
      if (val === 'transparent') {{
        if (!clearStyleProp(['backgroundColor', 'padding', 'borderRadius'])) return;
        showToast('已清除文字底色');
      }} else {{
        applySpanStyle({{ backgroundColor: val, padding: '1px 3px', borderRadius: '2px' }});
      }}
    }}

    function applyPreset(kind) {{
      if (kind === 'dashed' || kind === 'wavy') {{
        ensureEditActive();
        const rawR = restoreSelection();
        if (!rawR || rawR.collapsed) {{
          if (!warnIfTitleSelection()) showToast('请先用鼠标选中要修改的文字');
          return;
        }}
        pushFmtHistory();
        isolateRangeFromAncestorUnderlines(rawR);
        if (!applySpanStyle({{
          color: '#32436F',
          fontWeight: '700',
          textDecorationLine: 'underline',
          textDecorationStyle: kind,
          textDecorationColor: '#FFCA00',
          textDecorationThickness: '2px',
          textUnderlineOffset: '3px',
        }}, {{ skipHistory: true }})) return;
        pushFmtHistory();
        showToast(kind === 'dashed' ? '已套用：海荔深蓝加粗 + 黄虚线' : '已套用：海荔深蓝加粗 + 黄波浪');
      }} else if (kind === 'mintbg') {{
        if (!applySpanStyle({{
          backgroundColor: '#E2F4EE',
          color: '#32436F',
          fontWeight: '700',
          padding: '1px 5px',
          borderRadius: '3px',
        }})) return;
        showToast('已套用：薄荷绿柔底重点签');
      }} else if (kind === 'pinkbg') {{
        if (!applySpanStyle({{
          backgroundColor: '#FCE8EB',
          color: '#32436F',
          fontWeight: '700',
          padding: '1px 6px',
          borderRadius: '3px',
        }})) return;
        showToast('已套用：樱粉底重点签');
      }} else if (kind === 'goldbg') {{
        if (!applySpanStyle({{
          backgroundColor: '#FDF0D8',
          color: '#32436F',
          fontWeight: '700',
          padding: '1px 5px',
          borderRadius: '3px',
        }})) return;
        showToast('已套用：淡金底高亮');
      }}
    }}

    function toggleBlockIndent() {{
      ensureEditActive();
      const range = restoreSelection();
      const el = range && getActiveElement();
      if (!el || el === detailContentEl || el.closest('[data-hl-ui-locked]')) {{
        showToast('请先点击要缩进的正文段落');
        return;
      }}
      const block = findClosestBlock(el);
      if (block) {{
        const cur = getComputedStyle(block).textIndent;
        const hasIndent = cur && parseFloat(cur) > 4;
        applyBlockProp('textIndent', hasIndent ? '0px' : '2em');
      }}
    }}

    function applyBlockProp(prop, val) {{
      if (!val) return;
      ensureEditActive();
      const range = restoreSelection();
      const el = range && getActiveElement();
      if (!el || el === detailContentEl || el.closest('[data-hl-ui-locked]')) {{
        showToast('请先点击要调整的正文段落');
        return;
      }}
      const block = findClosestBlock(el);
      if (block) {{
        pushFmtHistory();
        block.style[prop] = val;
        pushFmtHistory();
        const saved = persistCurrentEdit();
        syncFmtInspector();
        if (saved) showToast('已更新当前段落样式');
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
        pushFmtHistory();
        try {{ document.execCommand('removeFormat', false, null); }} catch (e) {{}}
        pushFmtHistory();
        const saved = persistCurrentEdit();
        syncFmtInspector();
        if (saved) showToast('已清除选中区域文字格式');
        return;
      }}
      pushFmtHistory();
      const isolatedRange = isolateRangeFromAncestorUnderlines(range);
      const existing = findExactWrapperSpan(isolatedRange);
      const plain = isolatedRange.toString();
      const textNode = document.createTextNode(plain);
      if (existing) {{
        existing.replaceWith(textNode);
      }} else {{
        isolatedRange.deleteContents();
        isolatedRange.insertNode(textNode);
      }}
      const newRange = document.createRange();
      newRange.selectNodeContents(textNode);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(newRange);
      lastRange = newRange.cloneRange();
      pushFmtHistory();
      const saved = persistCurrentEdit();
      syncFmtInspector();
      if (saved) showToast('已清除选中文字格式');
    }}

    document.addEventListener('selectionchange', () => {{
      if (detailOverlay.classList.contains('open')) saveSelectionIfInside();
      if (document.getElementById('fmt-bar').classList.contains('open')) {{
        syncFmtInspector();
      }}
    }});
    document.getElementById('detail-content').addEventListener('mouseup', syncFmtInspector);
    document.getElementById('detail-content').addEventListener('keyup', syncFmtInspector);
    document.getElementById('detail-content').addEventListener('input', () => {{
      refreshLiveWordCount();
    }});
    document.getElementById('fmt-bar').addEventListener('mouseenter', syncFmtBarTop);

{QR_ENGINE_JS}
    const LIVE_STUDIO_BASE = 'https://616699170yg-lgtm.github.io/haili-wechat-studio/';
    let currentQrScope = 'article';
    let currentQrUrl = LIVE_STUDIO_BASE;

    function buildPreviewShareUrl(scope) {{
      const isPublic = /^https?:/i.test(window.location.protocol) && !/^(localhost|127\\.0\\.0\\.1)$/i.test(window.location.hostname);
      const base = isPublic
        ? (window.location.origin + window.location.pathname).replace(/index\\.html$/, '')
        : LIVE_STUDIO_BASE;
      if (scope !== 'article' || !currentArticle || currentArticle.isCustom) return base;
      const params = new URLSearchParams();
      const builtIns = STUDIO.articles.filter(x => !x.isCustom);
      const idx = builtIns.findIndex(x => x.id === currentArticle.id);
      if (idx >= 0) params.set('i', String(idx));
      else params.set('a', currentArticle.id);
      if (currentStyle === 'editorial') params.set('m', 'e');
      params.set('p', '1');
      if (activePublishDateStr) params.set('d', activePublishDateStr);
      return base + '?' + params.toString();
    }}

    function setQrScope(scope) {{
      currentQrScope = (scope === 'article' && currentArticle) ? 'article' : 'home';
      const url = buildPreviewShareUrl(currentQrScope);
      currentQrUrl = url;
      const tabArt = document.getElementById('qr-tab-article');
      const tabHome = document.getElementById('qr-tab-home');
      if (tabArt) tabArt.classList.toggle('active', currentQrScope === 'article');
      if (tabHome) {{
        tabHome.classList.toggle('active', currentQrScope === 'home');
        tabHome.textContent = `工作台总览（共 ${{STUDIO.articles.length}} 篇）`;
      }}
      const wrap = document.getElementById('qr-svg-wrap');
      if (wrap) wrap.innerHTML = buildQrSvg(url, 264);
      const txt = document.getElementById('qr-url-text');
      if (txt) txt.textContent = url;
      const link = document.getElementById('qr-open-link');
      if (link) link.href = url;
      const titleEl = document.getElementById('qr-modal-title');
      if (titleEl) titleEl.textContent = currentQrScope === 'article' ? '📱 扫码在手机看本篇' : '📱 扫码在手机看全部图文';
      const warn = document.getElementById('qr-draft-warn');
      if (warn) {{
        if (currentQrScope === 'article' && currentArticle?.isCustom) {{
          warn.textContent = '提示：这是一篇保存在当前电脑浏览器里的本地新建图文，扫码将打开线上工作台总览；如需发给他人看，可点「下载单篇 .html」或直接「复制富文本」。';
          warn.style.display = 'block';
        }} else {{
          warn.textContent = '提示：你刚在本机手改或拖入的本地图片仅保存在当前电脑浏览器里，手机扫码看到的是线上已同步版本。';
          const hasLocalEdit = currentQrScope === 'article' && currentArticle && !!getSavedEdit(currentArticle, currentStyle);
          warn.style.display = hasLocalEdit ? 'block' : 'none';
        }}
      }}
    }}

    function openQrModal(scope = 'article') {{
      hideImgActionBar();
      hideBlockInsertBar();
      flushPendingSave();
      const tabs = document.getElementById('qr-tabs');
      if (tabs) tabs.style.display = currentArticle ? 'flex' : 'none';
      setQrScope(scope);
      document.getElementById('qr-modal').classList.add('open');
    }}

    function closeQrModal() {{
      document.getElementById('qr-modal').classList.remove('open');
    }}

    function copyQrUrl() {{
      copyPlainText(currentQrUrl, '手机预览链接已复制');
    }}

    // ===== Source / External Xiumi Block Modal, Custom New Article & JSON Backup =====
    let savedInsertTargetForModal = null;
    function switchSourceTab(tab) {{
      const isSnippet = tab !== 'full';
      document.getElementById('src-tab-snippet').classList.toggle('active', isSnippet);
      document.getElementById('src-tab-full').classList.toggle('active', !isSnippet);
      document.getElementById('src-pane-snippet').style.display = isSnippet ? 'block' : 'none';
      document.getElementById('src-pane-full').style.display = isSnippet ? 'none' : 'block';
      if (!isSnippet && currentArticle) {{
        document.getElementById('src-full-ta').value = getCleanDetailHtml().trim();
      }}
    }}
    function openSourceModal(defaultTab = 'snippet') {{
      if (!currentArticle) return;
      savedInsertTargetForModal = (activeInsertBlock && isEditableInsertBlock(activeInsertBlock)) ? activeInsertBlock : null;
      hideImgActionBar();
      hideBlockInsertBar();
      flushPendingSave();
      document.getElementById('src-full-ta').value = getCleanDetailHtml().trim();
      switchSourceTab(defaultTab);
      document.getElementById('source-modal').classList.add('open');
    }}
    function closeSourceModal() {{
      document.getElementById('source-modal').classList.remove('open');
    }}
    function insertSanitizedSnippet() {{
      if (!currentArticle) return;
      const raw = (document.getElementById('src-snippet-ta').value || '').trim();
      if (!raw) {{ showToast('请先粘贴要插入的 HTML 代码'); return; }}
      const clean = sanitizeWeChatHtml(raw).trim();
      if (!clean) {{ showToast('未检测到有效可插入的排版内容（脚本或非法标签已过滤）'); return; }}
      ensureEditActive();
      const article = detailContentEl.firstElementChild;
      if (!article) return;
      pushFmtHistory();
      const holder = document.createElement('div');
      holder.innerHTML = clean;
      const wrap = document.createElement('section');
      wrap.setAttribute('data-hl-custom-snippet', '1');
      const pad = currentStyle === 'editorial' ? 'padding: 6px 22px 16px;' : 'margin: 12px 2px 16px;';
      wrap.setAttribute('style', `${{pad}} box-sizing: border-box;`);
      while (holder.firstChild) wrap.appendChild(holder.firstChild);
      const ref = (savedInsertTargetForModal && article.contains(savedInsertTargetForModal)) ? savedInsertTargetForModal : null;
      const endStart = firstEnding(article);
      if (ref) article.insertBefore(wrap, ref.nextSibling);
      else if (endStart && !window.__hlUnlockAll) article.insertBefore(wrap, endStart);
      else article.appendChild(wrap);
      ensureMobileSafeImages(detailContentEl);
      closeSourceModal();
      document.getElementById('src-snippet-ta').value = '';
      wrap.scrollIntoView?.({{ block: 'center' }});
      commitBlockChange(wrap, '已安全插入外部排版块（Cmd+Z 可撤销）');
    }}
    function applyFullSourceEdit() {{
      if (!currentArticle) return;
      const raw = (document.getElementById('src-full-ta').value || '').trim();
      if (!raw) {{ showToast('源码不能为空；如需恢复初版请点「还原默认稿」'); return; }}
      const clean = sanitizeWeChatHtml(raw).trim();
      if (!clean) {{ showToast('源码解析为空，未覆盖当前内容'); return; }}
      ensureEditActive();
      pushFmtHistory();
      if (/^<section\\b/i.test(clean)) {{
        detailContentEl.innerHTML = clean;
      }} else {{
        detailContentEl.innerHTML = `<section data-hl-theme="navy" style="letter-spacing: 0px; overflow-wrap: anywhere; box-sizing: border-box; font-size: 16px; color: #3E3E3E;">${{clean}}</section>`;
      }}
      repairChapterMarkers(detailContentEl);
      lockFixedBlocks(detailContentEl);
      ensureMobileSafeImages(detailContentEl);
      pushFmtHistory();
      persistCurrentEdit();
      refreshSideImageList();
      refreshLiveWordCount();
      closeSourceModal();
      showToast('已应用整篇 HTML 源码修改（Cmd+Z 可撤销）');
    }}

    function nextCustomSeq(customs) {{
      let maxN = customs.length;
      for (const c of customs) {{
        const m = String(c.title || c.shortName || '').match(/#?(\d+)/);
        if (m) maxN = Math.max(maxN, parseInt(m[1], 10) || 0);
      }}
      return maxN + 1;
    }}

    function createNewCustomArticle() {{
      if (currentArticle && !canLeaveDraft()) return;
      const tpl = STUDIO.starterTemplate;
      if (!tpl) {{ showToast('新建模板加载失败'); return; }}
      const now = new Date();
      const iso = formatIsoDay(now);
      const uid = Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 6);
      const id = 'custom-' + iso.replace(/-/g, '') + '-' + uid;
      const customs = loadCustomArticles();
      const seq = nextCustomSeq(customs);
      const title = `海荔新稿 #${{seq}}：点击标题直接改成你的正式推文标题`;
      const revO = 'cust-' + uid;
      const chosenCat = (activeFilter && activeFilter !== '待发布' && activeFilter !== '已发布') ? activeFilter : (tpl.category || '三大点');
      const rec = {{
        id,
        isCustom: true,
        date: iso,
        dateCompact: iso.replace(/-/g, ''),
        title,
        shortName: '海荔自建新稿' + seq,
        category: chosenCat,
        statusDefault: 'todo',
        hook: tpl.hook,
        openingSubtitle: tpl.openingSubtitle,
        cover: tpl.cover,
        theme: tpl.theme || 'navy',
        themeName: tpl.themeName || '海荔经典蓝',
        themePrimary: tpl.themePrimary || '#32436F',
        headerStyle: 'xiumi_sprite',
        headerStyleName: '原版雪碧图',
        wordCount: 260,
        cjkCount: 255,
        bodyImages: 1,
        searchText: title + ' ' + (tpl.hook || ''),
        htmlOriginal: tpl.htmlOriginal,
        htmlEditorial: tpl.htmlEditorial,
        revOriginal: revO,
        revEditorial: revO + 'e',
        hasEditorialWarn: false,
        staleAfter: '',
        staleNote: '',
        relPath: '',
      }};
      customs.unshift(rec);
      if (!saveCustomArticles(customs)) return;
      if (activeFilter === '已发布') activeFilter = '待发布';
      hydrateCustomArticles();
      renderKpis();
      renderPills();
      renderGrid();
      openDetail(id);
      if (detailContentEl.getAttribute('contenteditable') !== 'true') toggleEdit();
      showToast('已新建海荔图文（不限篇数，大容量存储已开启）');
    }}

    function duplicateCurrentAsNewArticle() {{
      if (!currentArticle || !canLeaveDraft()) return;
      const src = currentArticle;
      const now = new Date();
      const iso = formatIsoDay(now);
      const uid = Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 6);
      const id = 'custom-' + iso.replace(/-/g, '') + '-' + uid;
      const customs = loadCustomArticles();
      const savedOrig = getSavedEdit(src, 'original');
      const savedEd = getSavedEdit(src, 'editorial');
      const liveHtml = getCleanDetailHtml();
      const htmlOrig = currentStyle === 'original' ? liveHtml : (savedOrig?.html || src.htmlOriginal);
      const htmlEd = currentStyle === 'editorial' ? liveHtml : (savedEd?.html || src.htmlEditorial);
      const title = effectiveTitle(src) + '（副本）';
      const stats = computeBodyWordStats(detailContentEl);
      const imgs = getReplaceableImages(detailContentEl);
      const revO = 'cust-' + uid;
      const rec = {{
        id,
        isCustom: true,
        date: iso,
        dateCompact: iso.replace(/-/g, ''),
        title,
        shortName: src.shortName + '_副本',
        defaultStyle: currentStyle,
        category: src.category || '三大点',
        statusDefault: 'todo',
        hook: src.hook || '',
        openingSubtitle: src.openingSubtitle || '',
        cover: imgs.length ? imgs[0].src : src.cover,
        theme: currentThemeObj ? 'custom' : (src.theme || 'navy'),
        themeName: currentThemeObj?.name || src.themeName || '海荔经典蓝',
        themePrimary: currentThemeObj?.primary || src.themePrimary || '#32436F',
        headerStyle: 'xiumi_sprite',
        headerStyleName: '原版雪碧图',
        wordCount: stats.total || src.wordCount,
        cjkCount: stats.cjk || src.cjkCount,
        bodyImages: imgs.length || src.bodyImages,
        searchText: title + ' ' + (src.hook || ''),
        htmlOriginal: htmlOrig,
        htmlEditorial: htmlEd,
        revOriginal: revO,
        revEditorial: revO + 'e',
        hasEditorialWarn: false,
        staleAfter: '',
        staleNote: '',
        relPath: '',
      }};
      customs.unshift(rec);
      if (!saveCustomArticles(customs)) return;
      hydrateCustomArticles();
      renderKpis();
      renderPills();
      renderGrid();
      openDetail(id);
      showToast('已复制为独立新图文，可直接修改标题和正文');
    }}

    function deleteCustomArticle(id) {{
      const hit = STUDIO.articles.find(a => a.id === id && a.isCustom);
      if (!hit) return;
      if (!window.confirm(`确定删除自建图文「${{effectiveTitle(hit)}}」吗？删除前建议先导出备份或下载单篇 .html。`)) return;
      const customs = loadCustomArticles().filter(c => c.id !== id);
      if (!saveCustomArticles(customs)) return;
      const edits = loadEdits(true);
      if (edits) {{
        delete edits[editKey(id, 'original')];
        delete edits[editKey(id, 'editorial')];
        saveEdits(edits);
      }}
      const statuses = loadStatuses(true);
      if (statuses && id in statuses) {{
        delete statuses[id];
        saveStatuses(statuses);
      }}
      const titles = loadTitles(true);
      if (titles && id in titles) {{
        delete titles[id];
        saveTitles(titles);
      }}
      hydrateCustomArticles();
      renderKpis();
      renderPills();
      renderGrid();
      showToast('已删除自建图文');
    }}

    function openBackupModal() {{
      hideImgActionBar();
      hideBlockInsertBar();
      flushPendingSave();
      const edits = loadEdits();
      const titles = loadTitles();
      const customs = loadCustomArticles();
      const statuses = loadStatuses();
      const sumEl = document.getElementById('backup-summary');
      if (sumEl) {{
        sumEl.innerHTML = `当前浏览器已保存：<strong>${{Object.keys(edits).length}} 份</strong>手改版式草稿 · <strong>${{Object.keys(titles).length}} 条</strong>自定义标题 · <strong>${{customs.length}} 篇</strong>自建新图文 · <strong>${{Object.keys(statuses).length}} 条</strong>发布状态记录。<br><span style="font-size:12px;color:#666;">导出为 .json 文件后可发给同事或在另一台电脑一键导入还原。</span>`;
      }}
      document.getElementById('backup-modal').classList.add('open');
    }}
    function closeBackupModal() {{
      document.getElementById('backup-modal').classList.remove('open');
    }}
    function exportStudioBackupJson() {{
      flushPendingSave();
      const payload = {{
        app: 'haili-wechat-studio',
        version: 1,
        exportedAt: new Date().toISOString(),
        edits: loadEdits(),
        titles: loadTitles(),
        statuses: loadStatuses(),
        customArticles: loadCustomArticles(),
      }};
      const blob = new Blob([JSON.stringify(payload, null, 2)], {{ type: 'application/json;charset=utf-8' }});
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `海荔公众号工作台备份_${{formatIsoDay(new Date())}}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(a.href);
      showToast('已导出工作台备份 (.json)');
    }}
    function importStudioBackupFile(inputEl) {{
      const file = inputEl?.files?.[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {{
        inputEl.value = '';
        try {{
          const data = JSON.parse(String(reader.result || ''));
          if (!data || typeof data !== 'object' || (!data.edits && !data.customArticles && !data.statuses && !data.titles)) {{
            showToast('备份文件格式不正确，未导入');
            return;
          }}
          if (data.titles && typeof data.titles === 'object' && !Array.isArray(data.titles)) {{
            const curTitles = loadTitles(true) || {{}};
            Object.entries(data.titles).forEach(([k, v]) => {{
              if (typeof v === 'string' && v.trim()) curTitles[k] = v.trim();
            }});
            saveTitles(curTitles);
          }}
          if (Array.isArray(data.customArticles)) {{
            const existing = loadCustomArticles();
            const mergedMap = new Map(existing.map(c => [c.id, c]));
            data.customArticles.forEach(c => {{
              if (c && typeof c.id === 'string' && typeof c.htmlOriginal === 'string') {{
                mergedMap.set(c.id, {{
                  ...c,
                  isCustom: true,
                  htmlOriginal: sanitizeWeChatHtml(c.htmlOriginal),
                  htmlEditorial: sanitizeWeChatHtml(c.htmlEditorial || c.htmlOriginal),
                }});
              }}
            }});
            saveCustomArticles(Array.from(mergedMap.values()));
          }}
          if (data.edits && typeof data.edits === 'object' && !Array.isArray(data.edits)) {{
            const curEdits = loadEdits(true) || {{}};
            Object.entries(data.edits).forEach(([k, v]) => {{
              if (isUsableDraft(v)) {{
                curEdits[k] = {{ ...v, html: sanitizeWeChatHtml(v.html) }};
              }}
            }});
            saveEdits(curEdits);
          }}
          if (data.statuses && typeof data.statuses === 'object' && !Array.isArray(data.statuses)) {{
            const curSt = loadStatuses(true) || {{}};
            Object.entries(data.statuses).forEach(([k, v]) => {{
              if (v === 'done' || v === 'todo') curSt[k] = v;
            }});
            saveStatuses(curSt);
          }}
          hydrateCustomArticles();
          renderKpis();
          renderPills();
          renderGrid();
          if (currentArticle) renderDetail();
          closeBackupModal();
          showToast('备份导入成功，草稿与新建图文已恢复');
        }} catch (_) {{
          showToast('JSON 解析失败，请选择正确的工作台备份文件');
        }}
      }};
      reader.readAsText(file, 'utf-8');
    }}

    function syncPhoneBar() {{
      const b1 = document.getElementById('pp-orig-btn');
      const b2 = document.getElementById('pp-ed-btn');
      if (b1) b1.classList.toggle('active', currentStyle === 'original');
      if (b2) b2.classList.toggle('active', currentStyle === 'editorial');
    }}

    function exitPhonePreviewMode() {{
      document.body.classList.remove('phone-preview-mode');
      if (window.history && window.history.replaceState) {{
        window.history.replaceState(null, '', window.location.pathname);
      }}
      closeDetail();
    }}

    document.addEventListener('keydown', e => {{
      if (e.key === 'Escape' && document.getElementById('qr-modal').classList.contains('open')) {{
        closeQrModal();
      }}
    }});

    renderKpis();
    renderPills();
    renderGrid();

    // Hydrate unlimited IndexedDB storage (supports hundreds/thousands of articles beyond 5MB localStorage)
    const idbHydrationPromise = (async () => {{
      const db = await openStudioIdb();
      if (!db) return;
      const idbEntries = await new Promise(resolve => {{
        try {{
          const tx = db.transaction(IDB_STORE, 'readonly');
          const st = tx.objectStore(IDB_STORE);
          const out = {{}};
          let left = ALL_STORE_KEYS.length;
          for (const k of ALL_STORE_KEYS) {{
            const r = st.get(k);
            r.onsuccess = () => {{ if (r.result !== undefined) out[k] = r.result; if (--left === 0) resolve(out); }};
            r.onerror = () => {{ if (--left === 0) resolve(out); }};
          }}
        }} catch (_) {{
          resolve({{}});
        }}
      }});
      let changed = false;
      for (const k of ALL_STORE_KEYS) {{
        if (memCorrupt.has(k)) continue;
        if (dirtyBeforeIdb.has(k)) {{
          queueIdbPut(k, memStore.get(k));
          continue;
        }}
        const rawIdb = idbEntries[k];
        const isWrapped = !!(rawIdb && typeof rawIdb === 'object' && rawIdb.__hlWrapped === 1);
        const fromIdb = isWrapped ? rawIdb.val : rawIdb;
        const idbTs = isWrapped ? (Number(rawIdb.ts) || 0) : 0;
        const lsTs = (() => {{ try {{ return Number(localStorage.getItem(k + '__ts') || '0') || 0; }} catch (_) {{ return 0; }} }})();
        const idbOnlyFlag = (() => {{ try {{ return localStorage.getItem(k + '__idb_only') === '1'; }} catch (_) {{ return false; }} }})();
        if (fromIdb !== undefined) {{
          if (!memStore.has(k) || idbOnlyFlag || idbTs >= lsTs) {{
            if (JSON.stringify(memStore.get(k)) !== JSON.stringify(fromIdb)) {{
              memStore.set(k, fromIdb);
              changed = true;
            }}
          }} else {{
            queueIdbPut(k, memStore.get(k), lsTs || Date.now());
          }}
        }} else if (memStore.has(k)) {{
          queueIdbPut(k, memStore.get(k), lsTs || Date.now());
        }}
      }}
      if (changed) {{
        hydrateCustomArticles();
        renderKpis();
        renderPills();
        renderGrid();
        if (currentArticle) {{
          const refreshed = STUDIO.articles.find(x => x.id === currentArticle.id);
          if (refreshed) {{ currentArticle = refreshed; renderDetail(); }}
        }}
      }}
    }})();
    window.__hlIdbReady = idbHydrationPromise;

    // Deep-link support for mobile QR scan (?i=<idx> or ?a=<slug>&m=<mode>&d=<YYYY-MM-DD>&p=1)
    (() => {{
      const qs = new URLSearchParams(window.location.search);
      const idxParam = qs.get('i');
      const aidParam = qs.get('a') || qs.get('article');
      const m = qs.get('m') || qs.get('mode');
      const d = qs.get('d') || qs.get('date');
      const p = qs.get('p') || qs.get('preview');
      if (d && parseIsoDay(d)) activePublishDateStr = d;
      let art = null;
      const builtIns = STUDIO.articles.filter(x => !x.isCustom);
      if (idxParam !== null && /^\\d+$/.test(idxParam)) art = builtIns[Number(idxParam)] || null;
      if (!art && aidParam) art = STUDIO.articles.find(x => x.id === aidParam) || null;
      if (art) {{
        const isPhonePreview = (p === '1' || p === 'phone');
        if (isPhonePreview) {{
          document.body.classList.add('phone-preview-mode');
          currentViewport = 'mobile';
        }}
        openDetail(art.id);
        if (m === 'e' || m === 'editorial') setStyleMode('editorial');
        else if (m === 'o' || m === 'original') setStyleMode('original');
        if (isPhonePreview) {{
          setViewport('mobile');
          syncPhoneBar();
        }}
      }}
    }})();
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    build_studio()
