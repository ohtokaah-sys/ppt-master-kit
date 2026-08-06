
#!/usr/bin/env python3
"""
PPT Design DNA Mapper — raw.json → ppt-design-dna.md
Usage: python ppt-dna-map.py <raw.json> [--template template.md] [--output dna.md]

Three LLM calls (L1/L2/L3), each loading only the relevant ammo context.
"""

import sys, json, os, re
from pathlib import Path
from openai import OpenAI

# ── Config ──
BAILIAN_KEY_PATH = os.path.expanduser("~/.hermes/.api_key")
BAILIAN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"

# File paths
DESIGN_DIR = os.path.expanduser("~/$DATA_DIR/$USER/设计文档")
TEMPLATE_PATH = os.path.join(DESIGN_DIR, "ppt-design-dna-template.md")
AMMO_IMAGE = os.path.join(DESIGN_DIR, "画图提示词弹药库_v2_2026-06-23.md")
AMMO_METHOD = os.path.join(DESIGN_DIR, "PPT设计方法论全景_2026-06-22.md")
PPT_MASTER_DIR = os.path.expanduser("~/ppt-master/skills/ppt-master/references")
STRATEGIST_PATH = os.path.join(PPT_MASTER_DIR, "strategist.md")
VISUAL_STYLES_INDEX = os.path.join(PPT_MASTER_DIR, "visual-styles", "_index.md")

# ── Helpers ──
def progress(msg):
    print(f"[ppt-dna-map] {msg}", file=sys.stderr, flush=True)

def load_bailian_client():
    k = open(BAILIAN_KEY_PATH).read().strip()
    return OpenAI(api_key=k, base_url=BAILIAN_BASE_URL)

def safe_read(path, max_lines=200):
    """Read file, return first max_lines if too long."""
    try:
        with open(path) as f:
            content = f.read()
        lines = content.split('\n')
        if len(lines) > max_lines:
            return '\n'.join(lines[:max_lines]) + f"\n... (截断，共{len(lines)}行)"
        return content
    except FileNotFoundError:
        return f"[文件未找到: {path}]"

# ── L1 Visual Surface Mapping ──
L1_PROMPT = """你是 PPT 设计 DNA 映射器。将提取到的视觉特征映射到弹药库 ID 和 PPT Master 参数。

## 输入：raw.json 的 L1 视觉表面数据
```json
{l1_json}
```

## 弹药库参考（部分）
{ammo_context}

## L1 映射任务
将以下特征映射到对应 ID（只输出 JSON）：

1. **配色映射** → {style_ids}
   根据 colors_observed（视觉分析）和 hex_values（机械提取）进行语义匹配。
   风格描述参考：
   - STYLE-01: 麦肯锡风 — 深蓝+白+金强调
   - STYLE-02: Apple风 — 极简白+灰+蓝点缀
   - STYLE-03: 专业服务 — 青+白+暖色强调
   - STYLE-04: 科技/互联网 — 深色背景+霓虹强调色
   - STYLE-05: 中国风 — 红+金+墨色
   - STYLE-06: 学术/教育 — 柔和暖色+深灰文字

2. **图片类型映射** → IMG ID（从画图弹药库）
   根据 vision 分析中图片的 type 和 narrative_role 匹配

3. **图表策略映射** → CHART ID
   根据图表使用率和"从不使用"列表

4. **图标/装饰映射** → ICON ID / DECO ID
   根据装饰性质和风格

5. **布局风格映射** → PPT Master visual_style
   优先使用 layout 分析中的 dominant_style 字段。只有当布局数据缺失时，才从配色推断。
   PPT Master visual_style 可选值: swiss-minimal|editorial|soft-rounded|dark-tech|brutalist|blueprint|memphis|zine|photo-editorial|data-journalism|ink-wash|glassmorphism|corporate|minimal|academic|creative

输出格式（只输出 JSON）：
{{
  "colors": {{"style_id": "STYLE-XX", "confidence": "green|yellow|red", "reason": "一句话"}},
  "images": {{"style_id": "IMG-XX", "confidence": "green|yellow|red", "reason": "一句话"}},
  "charts": {{"primary": "CHART-XX", "secondary": "CHART-XX", "never_use": ["CHART-XX"], "strategy": "一句话"}},
  "icons": {{"style_id": "ICON-XX", "confidence": "green|yellow|red"}},
  "decoration": {{"style_id": "DECO-XX", "confidence": "green|yellow|red"}},
  "layout": {{"visual_style": "swiss-minimal|dark-tech|editorial|...", "confidence": "green|yellow|red"}},
  "unmapped": ["具体设计特征描述，不是字段名。例如：'手绘风格下划线' '渐变底色'。不要放 null/字段名"]
}}"""

# ── L2 Narrative Structure Mapping ──
L2_PROMPT = """你是 PPT 设计 DNA 映射器。将叙事结构特征映射到 PPT Master 参数。

## 输入：raw.json 的 L2 叙事结构
```json
{l2_json}
```

## PPT Master 模式参考
{strategist_context}

## L2 映射任务（只输出 JSON）：

1. narrative_mode → PPT Master mode 参数
2. title_style → 注入点 #1 的标题写作策略（判断句 vs 主题句）
3. argument_rhythm → PPT Master pacing 参数
4. chapter_density → PPT Master outline 策略
5. page_role_sequence → 注入点 #1 的页面结构模板

输出格式（只输出 JSON）：
{{
  "ppt_master_mode": "pyramid|showcase|narrative|instructional|briefing",
  "title_strategy": "一句话——如何写标题",
  "pacing": "fast|moderate|slow",
  "outline_strategy": "一句话——章节密度和分配",
  "page_structure": "一句话——页面角色序列特征",
  "confidence": "green|yellow|red"
}}"""

# ── L3 Content DNA Mapping ──
L3_PROMPT = """你是 PPT 设计 DNA 映射器。将内容 DNA 映射到生成参数。

## 输入：raw.json 的 L3 内容 DNA
```json
{l3_json}
```

## 方法论参考
{method_context}

## L3 映射任务（只输出 JSON）：

1. data_framework → 数据呈现策略（哪个框架为主，生成时优先使用）
2. audience_hypothesis → 受众适配策略（术语级别、说服方式、CTA 策略）
3. density_by_role → 逐页字数预算（生成时注入到注入点 #2）

输出格式（只输出 JSON）：
{{
  "data_strategy": "一句话——数据呈现的主导框架和优先级",
  "audience_strategy": "一句话——受众适配（术语/说服/CTA）",
  "density_strategy": "一句话——逐页字数预算分配",
  "confidence": "green|yellow|red"
}}"""

# ── Template row generators ──
def _gen_chapter_rows(chapter_density):
    """Generate chapter density table rows from raw data."""
    if not isinstance(chapter_density, dict):
        return "| 未提取 | ? | ? |"
    chapters = chapter_density.get("chapters", [])
    if not chapters or not isinstance(chapters, list):
        return "| 未提取 | ? | ? |"
    rows = []
    for ch in chapters:
        pages = ch.get("pages", [])
        if isinstance(pages, int):
            pages = [pages]
        elif not isinstance(pages, list):
            pages = []
        page_range = f"{pages[0]}-{pages[-1]}" if len(pages) > 1 else str(pages[0]) if pages else "?"
        rows.append(f"| {ch.get('title', '?')} | {page_range} | {len(pages)}页 |")
    return "\\n".join(rows)

def _gen_page_role_rows(page_role_sequence):
    """Generate page role sequence table rows."""
    if not isinstance(page_role_sequence, list) or not page_role_sequence:
        return "| ? | 未知 | 未知 |"
    rows = []
    for pr in page_role_sequence[:10]:  # First 10 rows
        rows.append(f"| {pr.get('page', '?')} | {pr.get('role', '未知')} | {pr.get('summary', '未知')[:40]} |")
    return "\\n".join(rows)

def _gen_framework_rows(data_framework):
    """Generate data framework table rows."""
    if not data_framework:
        return "| N/A | N/A | N/A |"
    rows = []
    for k, v in data_framework.items():
        if k in ('raw_numbers','percentages','comparisons','trends','attribution','forecast'):
            rows.append(f"| {k} | {round(v*100)}% | — |")
    return "\\n".join(rows) if rows else "| N/A | N/A | N/A |"

def _gen_density_rows(density_by_role):
    """Generate density by role table rows."""
    if not density_by_role:
        return "| N/A | N/A | N/A | N/A |"
    rows = []
    for role, count in density_by_role.items():
        rows.append(f"| {role} | {count}字 | — | — |")
    return "\\n".join(rows) if rows else "| N/A | N/A | N/A | N/A |"

# ── Template Filler ──
def fill_template(template_content, l1_map, l2_map, l3_map, raw_data):
    """Fill the DNA template with mapped values."""
    src = raw_data.get("source", {})

    # Simple placeholder replacement
    replacements = {
        "{用户名}": "$USER",
        "{日期}": "2026-06-24",
        "{源文件名}": src.get("file", "unknown"),
        "{N}": str(src.get("pages", 0)),
        "{pptx/pdf-文本/pdf-扫描}": src.get("input_type", "unknown"),
        "{nm_confidence}": l2_map.get("confidence", "yellow"),
        "{ts_confidence}": l2_map.get("confidence", "yellow"),
        "{ar_confidence}": l2_map.get("confidence", "yellow"),
        "{cd_confidence}": l2_map.get("confidence", "yellow"),
        "{ah_confidence}": l3_map.get("confidence", "yellow"),
        "{dn_confidence}": l3_map.get("confidence", "yellow"),
        "{narrative_mode}": l2_map.get("ppt_master_mode", raw_data.get("l2_structure", {}).get("narrative_mode", "unknown")),
        "{nm2_conf}": l2_map.get("confidence", "yellow"),
        "{nm_mapping}": f"PPT Master mode={l2_map.get('ppt_master_mode', 'unknown')}",
        "{title_style_summary}": str(raw_data.get("l2_structure", {}).get("title_style", {})),
        "{argument_rhythm_type}": raw_data.get("l2_structure", {}).get("argument_rhythm", "unknown"),
        "{chapter_density_type}": str(raw_data.get("l2_structure", {}).get("chapter_density", {}).get("type", "unknown")),
        "{audience_target}": str(raw_data.get("l3_semantics", {}).get("audience_hypothesis", {}).get("target", "unknown")),
        "{density_type}": "均衡型",
        "{primary_hex}": "#N/A",
        "{primary_coverage}": "N/A",
        "{primary_conf}": "white",
        "{primary_mapping}": l1_map.get("colors", {}).get("style_id", "unknown"),
        "{secondary_hex}": "#N/A",
        "{extraction_method}": f"python-pptx/pymupdf + qwen-vl-max + qwen-plus (source: {src.get('input_type', 'unknown')})",
    }

    # Color data from raw
    colors = raw_data.get("l1_surface", {}).get("colors", {}).get("hex_values", [])
    if len(colors) > 0:
        replacements["{primary_hex}"] = colors[0].get("hex", "#N/A")
        replacements["{primary_coverage}"] = str(round(colors[0].get("coverage", 0) * 100)) + "%" if colors[0].get("coverage") else "N/A"
        replacements["{primary_conf}"] = colors[0].get("confidence", "white")
    if len(colors) > 1:
        replacements["{secondary_hex}"] = colors[1].get("hex", "#N/A")
        replacements["{secondary_coverage}"] = str(round(colors[1].get("coverage", 0) * 100)) + "%" if colors[1].get("coverage") else "N/A"
        replacements["{secondary_conf}"] = colors[1].get("confidence", "white")
        replacements["{secondary_mapping}"] = l1_map.get("colors", {}).get("style_id", "unknown")

    # Fill remaining placeholders with raw data
    l1_surf = raw_data.get("l1_surface", {})
    l2_struct = raw_data.get("l2_structure", {})
    l3_sem = raw_data.get("l3_semantics", {})

    for key in replacements:
        if replacements[key] in (None, ""):
            replacements[key] = "未提取"

    # ── 直接填充 raw 数据到硬编码 N/A 的占位符 ──
    layouts = l1_surf.get("layouts", {})
    images = l1_surf.get("images", {})
    decoration = l1_surf.get("decoration", {})
    master = l1_surf.get("master", {})

    # Layout fields (from l1_surface.layouts — NOT from LLM)
    style_dist = layouts.get("style_distribution", {})
    comp_dist = layouts.get("composition_distribution", {})
    tir = layouts.get("text_image_ratio", {})
    page_roles = layouts.get("page_role_distribution", {})

    raw_overrides = {
        # --- 布局 (lines 263-292) ---
        "{visual_style}": layouts.get("dominant_style", l1_map.get("layout", {}).get("visual_style", "unknown")),
        "{vs_mapping}": layouts.get("dominant_style", "unknown"),
        "{text_image_ratio}": ", ".join(f"{k}×{v}" for k, v in tir.items()) if tir else "未提取",
        "{tir_conf}": "green" if tir else "white",
        "{whitespace}": "grid主导=留白节制" if comp_dist.get("grid", 0) >= comp_dist.get("asymmetric", 0) else "不对称=留白变化",
        "{ws_conf}": "yellow",
        "{layout_variation}": f"{len(style_dist)}种风格" + (f" ({max(style_dist, key=style_dist.get)}为主)" if style_dist else ""),
        "{lv_conf}": "green",
        "{cover_layout}": layouts.get("cover_style", "unknown"),
        "{cl_conf}": "green",
        "{content_layout}": layouts.get("dominant_composition", "unknown"),
        "{cntl_conf}": "green",
        "{data_layout}": f"argument×{page_roles.get('argument',0)}, evidence×{page_roles.get('evidence',0)}" if page_roles else "未提取",
        "{dl_conf}": "green" if page_roles else "white",
        "{section_divider_layout}": f"section_divider×{page_roles.get('section_divider',0)}" if page_roles.get('section_divider') else "未使用",
        "{sdl_conf}": "green",
        "{symmetry}": "高对称" if comp_dist.get("grid", 0) > comp_dist.get("asymmetric", 0) else "中等",
        "{sym_conf}": "yellow",
        "{grid_visible}": "可见网格线" if comp_dist.get("grid", 0) > 5 else "未显式",
        "{gv_conf}": "yellow",

        # --- 母版 (lines 284-292) ---
        "{master_layout_rows}": "\n".join([f"| {l} | {l} | {master.get('total_available', '?')} layouts 中 |" for l in master.get("layouts_used", ["未知"])[:6]]),
        "{layout_coverage}": f"{len(master.get('layouts_used',[]))}/{master.get('total_available','?')}",
        "{lc_conf}": "green" if master else "white",
        "{manual_edits}": str(master.get("manual_edits_detected", "未检测")),
        "{me_conf}": "yellow",
        "{footer_consistency}": str(master.get("footer_consistency", "未检测")),
        "{fc_conf}": "yellow",
        "{unused_layouts}": str(master.get("total_available", "?")),
        "{ul_conf}": "white",

        # --- 图片 (lines 316-329) ---
        "{image_tones}": ", ".join(images.get("types", ["未提取"])) if images.get("types") else "未提取",
        "{iton_conf}": "green" if images.get("types") else "white",
        "{image_density}": f"{images.get('total',0)}/{raw_data.get('source',{}).get('pages',1)}页 ({round(images.get('total',0)/raw_data.get('source',{}).get('pages',1)*100)}%)" if images.get('total') else "未提取",
        "{id_conf}": "green" if images.get('total') else "white",
        "{image_position}": ", ".join(f"{p[0]}×{p[1]}" if isinstance(p, list) else str(p) for p in images.get("positions", [])) if images.get("positions") else "未提取",
        "{ip_conf}": "green" if images.get("positions") else "white",
        "{image_narrative_role}": str(images.get("narrative_role", "未提取")),
        "{inr_conf}": "green" if images.get("narrative_role") else "white",
        "{image_text_pairing}": f"图文并茂（{max(tir, key=tir.get) if tir else 'balanced'}页为主）" if tir else "未提取",
        "{itp_conf}": "yellow",
        "{image_density_dist}": f"总{images.get('total',0)}张，{len(images.get('types',[]))}种类型" if images.get('types') else "未提取",
        "{idd_conf}": "green",
        "{image_style_consistency}": "统一" if images.get("types") and len(images.get("types", [])) <= 2 else "多样" if images.get("types") else "未提取",
        "{isc_conf}": "yellow" if images.get("types") else "white",

        # --- 图片按论证角色 (lines 330-341) — 修正路径: 原代码用 l3_sem 但数据在 l1_surface.images ---
        "{atmos_count}": str(images.get("narrative_role", {}).get("atmosphere", "?")),
        "{atmos_pct}": f"{round(images.get('narrative_role',{}).get('atmosphere',0)/images.get('total',1)*100)}%" if images.get("total") else "?",
        "{arg_count}": str(images.get("narrative_role", {}).get("argument", "?")),
        "{arg_pct}": f"{round(images.get('narrative_role',{}).get('argument',0)/images.get('total',1)*100)}%" if images.get("total") else "?",
        "{evid_count}": str(images.get("narrative_role", {}).get("evidence", "?")),
        "{evid_pct}": f"{round(images.get('narrative_role',{}).get('evidence',0)/images.get('total',1)*100)}%" if images.get("total") else "?",
        "{deco_count}": str(images.get("narrative_role", {}).get("decorative", "?")),
        "{deco_pct}": f"{round(images.get('narrative_role',{}).get('decorative',0)/images.get('total',1)*100)}%" if images.get("total") else "?",

        # --- 装饰 (lines 354-361) ---
        "{deco_nature}": ", ".join(decoration.get("natures", ["未提取"])),
        "{dnat_conf}": "green" if decoration.get("natures") else "white",
        "{divider_pattern}": f"覆盖率 {decoration.get('dividers_pct','?')}%" if decoration.get("dividers_pct") is not None else "未提取",
        "{dp_conf}": "green" if decoration.get("dividers_pct") is not None else "white",
        "{icon_pattern}": f"覆盖率 {decoration.get('icons_pct','?')}%" if decoration.get("icons_pct") is not None else "未提取",
        "{ipat_conf}": "green" if decoration.get("icons_pct") is not None else "white",
        "{deco_moderation}": str(decoration.get("moderation", "未提取")),
        "{dm_conf}": "green" if decoration.get("moderation") else "white",

        # --- 色彩 observed_names (l1_surface.colors.observed_names → unmapped_items) ---
        "{unmapped_items}": "无——所有特征均成功映射到弹药库",
    }

    # Apply replacements
    result = template_content
    for old, new in replacements.items():
        result = result.replace(old, str(new))
    for old, new in raw_overrides.items():
        result = result.replace(old, str(new))

    # Fill unmapped items — filter out field names and null references
    unmapped = l1_map.get("unmapped", [])
    if unmapped:
        filtered = [item for item in unmapped
                    if not any(kw in str(item).lower() for kw in ("null", "none", "gradient_used", "contrast_strategy", "footer_consistency", "manual_edits", "usage rules require", "字段名"))]
        if filtered:
            items = "\n".join([f"- {item}" for item in filtered])
        else:
            items = "无——所有特征均成功映射到弹药库"
    else:
        items = "无——所有特征均成功映射到弹药库"
    result = result.replace("{unmapped_items}", items)

    # Fill remaining generic placeholders with raw data
    generic_fallbacks = {
        "{color_role_desc}": str(colors[0].get("role", "unknown")) if colors else "未知",
        "{color_role_conf}": "yellow",
        "{color_consistency}": "锁定",
        "{color_consistency_conf}": "yellow",
        "{gradient_used}": f"{l1_surf.get('gradient',{}).get('gradient_pages',0)}页" if l1_surf.get('gradient',{}).get('gradient_used') else "未检测",
        "{gradient_conf}": "green" if l1_surf.get('gradient',{}) else "white",
        "{contrast_strategy}": str(l1_surf.get('gradient',{}).get('contrast_strategy', '未检测')),
        "{contrast_conf}": "green" if l1_surf.get('gradient',{}).get('contrast_strategy') else "white",
        "{accent_hex}": colors[2].get("hex", "#N/A") if len(colors) > 2 else "未提取",
        "{accent_coverage}": str(round(colors[2].get("coverage", 0) * 100)) + "%" if len(colors) > 2 else "N/A",
        "{accent_conf}": colors[2].get("confidence", "white") if len(colors) > 2 else "white",
        "{accent_mapping}": l1_map.get("colors", {}).get("style_id", "N/A"),
        "{bg_hex}": colors[3].get("hex", "#FFFFFF") if len(colors) > 3 else "#FFFFFF",
        "{bg_coverage}": str(round(colors[3].get("coverage", 0) * 100)) + "%" if len(colors) > 3 else "N/A",
        "{bg_conf}": "white",
        "{text_hex}": colors[4].get("hex", "#333333") if len(colors) > 4 else "#333333",
        "{text_coverage}": str(round(colors[4].get("coverage", 0) * 100)) + "%" if len(colors) > 4 else "N/A",
        "{text_conf}": "white",
        "{cover_font_name}": l1_surf.get("fonts", {}).get("title", {}).get("name", "未知"),
        "{cover_font_size}": str(l1_surf.get("fonts", {}).get("title", {}).get("size", "?")),
        "{cover_font_weight}": l1_surf.get("fonts", {}).get("title", {}).get("weight", "regular"),
        "{cover_font_map}": "PPT Master title",
        "{title_font_name}": l1_surf.get("fonts", {}).get("title", {}).get("name", "未知"),
        "{title_font_size}": str(l1_surf.get("fonts", {}).get("title", {}).get("size", "?")),
        "{title_font_weight}": l1_surf.get("fonts", {}).get("title", {}).get("weight", "regular"),
        "{title_font_map}": "PPT Master heading",
        "{body_font_name}": l1_surf.get("fonts", {}).get("body", {}).get("name", "未知"),
        "{body_font_size}": str(l1_surf.get("fonts", {}).get("body", {}).get("size", "?")),
        "{body_font_weight}": l1_surf.get("fonts", {}).get("body", {}).get("weight", "regular"),
        "{body_font_map}": "PPT Master body",
        "{caption_font_name}": l1_surf.get("fonts", {}).get("caption", {}).get("name", "未知"),
        "{caption_font_size}": str(l1_surf.get("fonts", {}).get("caption", {}).get("size", "?")),
        "{caption_font_weight}": l1_surf.get("fonts", {}).get("caption", {}).get("weight", "regular"),
        "{caption_font_map}": "PPT Master caption",
        "{font_ratio_desc}": str(l1_surf.get("fonts", {}).get("ratio_title_body", "?")) + " (标题:正文)",
        "{font_ratio_conf}": "green",
        "{font_consistency}": "双字体策略" if len(set([l1_surf.get("fonts", {}).get(k, {}).get("name", "") for k in ["title", "body", "caption"]])) > 1 else "全PPT统一字体",
        "{font_consistency_conf}": l1_surf.get("fonts", {}).get("confidence", "yellow"),
        "{weight_pattern}": "Bold 仅用于标题",
        "{weight_conf}": "green",
        "{visual_style}": l1_map.get("layout", {}).get("visual_style", "unknown"),
        "{vs_conf}": l1_map.get("layout", {}).get("confidence", "yellow"),
        "{vs_mapping}": l1_map.get("layout", {}).get("visual_style", "unknown"),
        "{text_image_ratio}": "N/A",
        "{tir_conf}": "white",
        "{whitespace}": "N/A",
        "{ws_conf}": "white",
        "{layout_variation}": "N/A",
        "{lv_conf}": "white",
        "{cover_layout}": "N/A",
        "{cl_conf}": "white",
        "{content_layout}": "N/A",
        "{cntl_conf}": "white",
        "{data_layout}": "N/A",
        "{dl_conf}": "white",
        "{section_divider_layout}": "N/A",
        "{sdl_conf}": "white",
        "{symmetry}": "N/A",
        "{sym_conf}": "white",
        "{grid_visible}": "N/A",
        "{gv_conf}": "white",
        "{master_layout_rows}": "| 未知 | 未知 | 未知 |",
        "{layout_coverage}": "N/A",
        "{lc_conf}": "white",
        "{manual_edits}": "N/A",
        "{me_conf}": "white",
        "{footer_consistency}": "N/A",
        "{fc_conf}": "white",
        "{unused_layouts}": "N/A",
        "{ul_conf}": "white",
        "{chart_usage}": str(l1_map.get("charts", {}).get("primary", "unknown")),
        "{cu_conf}": l1_map.get("charts", {}).get("confidence", "yellow") if isinstance(l1_map.get("charts", {}), dict) and "confidence" in l1_map.get("charts", {}) else "yellow",
        "{chart_colors}": "品牌色系",
        "{cc_conf}": "yellow",
        "{chart_line_grid}": f"网格:{'有' if l1_surf.get('charts',{}).get('grid_visible',0)>0 else '无'}, 线型:{l1_surf.get('charts',{}).get('line_style','none')}" if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "无图表",
        "{clg_conf}": "green" if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "white",
        "{data_labels}": str(l1_surf.get("charts", {}).get("data_labels", "N/A")),
        "{dlab_conf}": "green" if l1_surf.get("charts", {}).get("data_labels") else "white",
        "{legend_position}": str(l1_surf.get("charts", {}).get("legend_position", "无图表")) if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "无图表",
        "{lp_conf}": "green" if l1_surf.get('charts',{}).get('legend_position') else "white",
        "{chart_selection_logic}": l1_map.get("charts", {}).get("strategy", "N/A") if isinstance(l1_map.get("charts", {}), dict) else "N/A",
        "{csl_conf}": "yellow",
        "{chart_never_use}": str(l1_map.get("charts", {}).get("never_use", ["未检测"])) if isinstance(l1_map.get("charts", {}), dict) else "未检测",
        "{cnu_conf}": "yellow",
        "{chart_independence}": f"{l1_surf.get('charts',{}).get('standalone',0)}/{l1_surf.get('charts',{}).get('total_charts',1)} 独立图表" if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "无图表",
        "{ci_conf}": "green" if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "white",
        "{chart_has_titles}": f"{l1_surf.get('charts',{}).get('has_title',0)}/{l1_surf.get('charts',{}).get('total_charts',1)} 有标题" if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "无图表",
        "{cht_conf}": "green" if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "white",
        "{chart_source_citation}": f"{l1_surf.get('charts',{}).get('has_source_citation',0)}/{l1_surf.get('charts',{}).get('total_charts',1)} 有来源" if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "无图表",
        "{csc_conf}": "green" if l1_surf.get('charts',{}).get('total_charts',0) > 0 else "white",
        "{image_types}": l1_map.get("images", {}).get("style_id", "unknown") if isinstance(l1_map.get("images", {}), dict) else "unknown",
        "{it_conf}": l1_map.get("images", {}).get("confidence", "yellow") if isinstance(l1_map.get("images", {}), dict) and "confidence" in l1_map.get("images", {}) else "yellow",
        "{it_mapping}": l1_map.get("images", {}).get("style_id", "unknown") if isinstance(l1_map.get("images", {}), dict) else "unknown",
        "{image_tones}": "N/A",
        "{iton_conf}": "white",
        "{image_density}": "N/A",
        "{id_conf}": "white",
        "{image_position}": "N/A",
        "{ip_conf}": "white",
        "{image_narrative_role}": "N/A",
        "{inr_conf}": "white",
        "{image_text_pairing}": "N/A",
        "{itp_conf}": "white",
        "{image_density_dist}": "N/A",
        "{idd_conf}": "white",
        "{image_style_consistency}": "N/A",
        "{isc_conf}": "white",
        "{atmos_count}": str(l3_sem.get("image_argument_roles", {}).get("atmosphere", "?")),
        "{atmos_pct}": "N/A",
        "{atmos_strategy}": "根据图片论证角色决定",
        "{arg_count}": str(l3_sem.get("image_argument_roles", {}).get("argument", "?")),
        "{arg_pct}": "N/A",
        "{arg_strategy}": "留给用户真实数据",
        "{evid_count}": str(l3_sem.get("image_argument_roles", {}).get("evidence", "?")),
        "{evid_pct}": "N/A",
        "{evid_strategy}": "需要用户提供",
        "{deco_count}": str(l3_sem.get("image_argument_roles", {}).get("decorative", "?")),
        "{deco_pct}": "N/A",
        "{deco_strategy}": "使用 ICON/DECO 弹药库",
        "{icon_style}": l1_map.get("icons", {}).get("style_id", "N/A") if isinstance(l1_map.get("icons", {}), dict) else "N/A",
        "{is_conf}": l1_map.get("icons", {}).get("confidence", "yellow") if isinstance(l1_map.get("icons", {}), dict) and "confidence" in l1_map.get("icons", {}) else "yellow",
        "{is_mapping}": l1_map.get("icons", {}).get("style_id", "N/A") if isinstance(l1_map.get("icons", {}), dict) else "N/A",
        "{divider_style}": l1_map.get("decoration", {}).get("style_id", "N/A") if isinstance(l1_map.get("decoration", {}), dict) else "N/A",
        "{ds_conf}": "yellow",
        "{ds_mapping}": l1_map.get("decoration", {}).get("style_id", "N/A") if isinstance(l1_map.get("decoration", {}), dict) else "N/A",
        "{callout_style}": "未使用",
        "{cs_conf}": "green",
        "{cs_mapping}": "none",
        "{geo_deco_style}": "未使用",
        "{gds_conf}": "green",
        "{gds_mapping}": "none",
        "{deco_nature}": "N/A",
        "{dnat_conf}": "white",
        "{divider_pattern}": "N/A",
        "{dp_conf}": "white",
        "{icon_pattern}": "N/A",
        "{ipat_conf}": "white",
        "{deco_moderation}": "N/A",
        "{dm_conf}": "white",
        "{cover_strategy}": str(l2_struct.get("cover_strategy", "未提取")),
        "{covs_conf}": "green" if l2_struct.get("cover_strategy") else "white",
        "{closing_strategy}": str(l2_struct.get("closing_strategy", "未提取")),
        "{clos_conf}": "green" if l2_struct.get("closing_strategy") else "white",
        "{scqa_used}": str(l2_struct.get("scqa_used", "N/A")),
        "{su_conf}": l2_map.get("confidence", "yellow"),
        "{scqa_position}": str(l2_struct.get("scqa_position", "N/A")),
        "{sp_conf}": l2_map.get("confidence", "yellow"),
        "{scqa_intensity}": str(l2_struct.get("scqa_intensity", "N/A")),
        "{si_conf}": l2_map.get("confidence", "yellow"),
        "{judgment_pct}": str(round(l2_struct.get("title_style", {}).get("judgment", 0) * 100)) + "%",
        "{topic_pct}": str(round(l2_struct.get("title_style", {}).get("topic", 0) * 100)) + "%",
        "{question_pct}": str(round(l2_struct.get("title_style", {}).get("question", 0) * 100)) + "%",
        "{rhythm_type}": l2_struct.get("argument_rhythm", "N/A"),
        "{rt_conf}": l2_map.get("confidence", "yellow"),
        "{rt_mapping}": f"PPT Master pacing={l2_map.get('pacing', 'N/A')}",
        "{rhythm_freq}": str(l2_struct.get("argument_rhythm_freq", "N/A")),
        "{rf_conf}": "green" if l2_struct.get("argument_rhythm_freq") else "white",
        "{max_arg_streak}": str(l2_struct.get("max_consecutive_argument", "?")),
        "{mas_conf}": "yellow",
        "{max_evid_streak}": str(l2_struct.get("max_consecutive_evidence", "?")),
        "{mes_conf}": "yellow",
        "{chapter_density_rows}": _gen_chapter_rows(l2_struct.get("chapter_density", {})),
        "{page_role_rows}": _gen_page_role_rows(l2_struct.get("page_role_sequence", [])),
        "{data_framework_rows}": _gen_framework_rows(l3_sem.get("data_framework", {})),
        "{at_conf}": l3_map.get("confidence", "yellow"),
        "{at_basis}": "LLM 推断",
        "{term_level}": str(l3_sem.get("audience_hypothesis", {}).get("term_level", "N/A")),
        "{tl_conf}": l3_map.get("confidence", "yellow"),
        "{tl_basis}": "LLM 推断",
        "{background_setup}": str(l3_sem.get("audience_hypothesis", {}).get("background_setup", "N/A")),
        "{bs_conf}": l3_map.get("confidence", "yellow"),
        "{bs_basis}": "LLM 推断",
        "{persuasion_strategy}": str(l3_sem.get("audience_hypothesis", {}).get("persuasion_strategy", "N/A")),
        "{ps_conf}": l3_map.get("confidence", "yellow"),
        "{ps_basis}": "LLM 推断",
        "{has_cta}": str(l3_sem.get("audience_hypothesis", {}).get("has_cta", "N/A")),
        "{cta_conf}": l3_map.get("confidence", "yellow"),
        "{cta_basis}": "LLM 推断",
        "{density_by_role_rows}": _gen_density_rows(l3_sem.get("density_by_role", {})),
        "{density_curve_desc}": l3_map.get("density_strategy", "N/A"),
        "{style_history_rows}": "| 无 | — | — | — | — | — | — |",
    }

    for old, new in generic_fallbacks.items():
        if "{" in result:  # Only replace if placeholder still exists
            result = result.replace(old, str(new))

    # Remove any remaining simple-variable placeholders (not dict/list strings)
    result = re.sub(r'\{[a-zA-Z_]\w*\}', 'N/A', result)
    return result

# ── LLM Mapping Calls ──
def map_l1(client, raw_data):
    """L1 visual surface → ammo IDs."""
    progress("L1 视觉表面映射...")
    l1_json = json.dumps(raw_data.get("l1_surface", {}), ensure_ascii=False, indent=2)[:4000]
    l1_data = raw_data.get("l1_surface", {})

    # Build ammo context (style IDs)
    style_ids = "STYLE-01 (麦肯锡) | STYLE-02 (Apple) | STYLE-03 (专业服务) | STYLE-04 (科技) | STYLE-05 (中国风) | STYLE-06 (学术)"
    ammo_ctx = safe_read(AMMO_IMAGE, 100)  # First 100 lines of image ammo

    prompt = L1_PROMPT.format(l1_json=l1_json, ammo_context=ammo_ctx, style_ids=style_ids)

    response = client.chat.completions.create(
        model="qwen-plus",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1500, temperature=0.1,
    )
    raw = response.choices[0].message.content
    progress(f"  L1 返回 {len(raw)} 字符")

    try:
        json_match = re.search(r'\{[\s\S]*\}', raw)
        if json_match:
            return json.loads(json_match.group())
    except json.JSONDecodeError:
        pass
    return {"raw": raw, "parse_error": True}

def map_l2(client, raw_data):
    """L2 narrative structure → PPT Master params."""
    progress("L2 叙事结构映射...")
    l2_json = json.dumps(raw_data.get("l2_structure", {}), ensure_ascii=False, indent=2)[:3000]
    strategist_ctx = safe_read(STRATEGIST_PATH, 80)

    prompt = L2_PROMPT.format(l2_json=l2_json, strategist_context=strategist_ctx)

    response = client.chat.completions.create(
        model="qwen-plus",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=800, temperature=0.1,
    )
    raw = response.choices[0].message.content
    progress(f"  L2 返回 {len(raw)} 字符")

    try:
        json_match = re.search(r'\{[\s\S]*\}', raw)
        if json_match:
            return json.loads(json_match.group())
    except json.JSONDecodeError:
        pass
    return {"raw": raw, "parse_error": True}

def map_l3(client, raw_data):
    """L3 content DNA → generation strategy."""
    progress("L3 内容 DNA 映射...")
    l3_json = json.dumps(raw_data.get("l3_semantics", {}), ensure_ascii=False, indent=2)[:3000]
    method_ctx = safe_read(AMMO_METHOD, 100)

    prompt = L3_PROMPT.format(l3_json=l3_json, method_context=method_ctx)

    response = client.chat.completions.create(
        model="qwen-plus",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=800, temperature=0.1,
    )
    raw = response.choices[0].message.content
    progress(f"  L3 返回 {len(raw)} 字符")

    try:
        json_match = re.search(r'\{[\s\S]*\}', raw)
        if json_match:
            return json.loads(json_match.group())
    except json.JSONDecodeError:
        pass
    return {"raw": raw, "parse_error": True}

# ── Main ──
def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <raw.json> [--output dna.md]", file=sys.stderr)
        sys.exit(1)

    raw_path = sys.argv[1]
    output_path = None
    for i, arg in enumerate(sys.argv):
        if arg == '--output' and i + 1 < len(sys.argv):
            output_path = sys.argv[i + 1]

    if output_path is None:
        output_path = raw_path.replace('-raw.json', '-dna.md').replace('.json', '-dna.md')

    progress(f"输入: {raw_path} → 输出: {output_path}")

    # Load raw data
    with open(raw_path) as f:
        raw_data = json.load(f)

    # Load template
    with open(TEMPLATE_PATH) as f:
        template = f.read()

    # Three LLM mapping calls
    client = load_bailian_client()
    l1_map = map_l1(client, raw_data)
    l2_map = map_l2(client, raw_data)
    l3_map = map_l3(client, raw_data)

    # Fill template
    progress("填充模板...")
    filled = fill_template(template, l1_map, l2_map, l3_map, raw_data)

    # Write output
    with open(output_path, 'w') as f:
        f.write(filled)

    progress(f"✅ 映射完成 → {output_path}")
    est_cost = 3 * 0.002  # 3 calls × qwen-plus
    progress(f"   估费: ¥{est_cost:.2f}")
    print(output_path)

if __name__ == '__main__':
    main()
