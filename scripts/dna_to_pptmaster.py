
#!/usr/bin/env python3
"""
DNA → PPT Master 注入桥 (Injection Bridge)
===========================================
将 dna-*-v8-raw.json 映射到 ppt-master 31 个注入点。
输出 dna_injection.json 供IM对话 skill 消费。

输入: raw.json 路径
输出: dna_injection.json + 可选的 design_requirements.md

作者: $AGENT_NAME | 日期: 2026-06-23 | 版本: v1.0
"""

import json, sys, os
from collections import Counter
from pathlib import Path

# Schema 校验——消费侧必须先验证 raw.json 结构
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dna_schema import validate, sget

# ── 注入点映射表 ──

def map_colors_to_injection(l1):
    """L1.colors → 注入点 #11 Color"""
    colors = l1.get("colors", {})
    hex_values = colors.get("hex_values", [])
    
    # 从 hex_values 数组提取各角色色值
    palette = []
    primary_hex = ""
    for entry in hex_values:
        role = entry.get("role", "")
        hex_code = entry.get("hex", "")
        palette.append({"role": role, "hex": hex_code})
        if role == "primary":
            primary_hex = hex_code
    
    result = {
        "injection_point": 11,
        "field": "color",
        "primary": primary_hex or (palette[0]["hex"] if palette else ""),
        "palette": palette,
        "source": "L1.colors",
    }
    return result

def map_fonts_to_injection(l1):
    """L1.fonts → 注入点 #12 Typography"""
    fonts = l1.get("fonts", {})
    
    # fonts 可能是 dict 含 name/size/weight 字段
    def fmt_font(f):
        if isinstance(f, dict):
            return f"{f.get('name','微软雅黑')} {f.get('size','')}pt {f.get('weight','regular')}"
        return str(f) if f else "微软雅黑"
    
    title_font = fmt_font(fonts.get("title", ""))
    body_font = fmt_font(fonts.get("body", ""))
    
    result = {
        "injection_point": 12,
        "field": "typography",
        "title_font": title_font or "微软雅黑",
        "body_font": body_font or "微软雅黑",
        "source": "L1.fonts",
    }
    return result

def compute_visual_density(l1, l2, source_data):
    """计算视觉密度 1-10：梯度+装饰+图片策略+图密度加权。
    指导 PPT Master visual_style 选择——低分→极简，高分→富媒体。"""
    score = 0
    # gradient_used → 0 or 2
    gradient = l1.get("gradient", {})
    if gradient.get("gradient_used", False):
        score += 2
    # decoration_frequency → 0-3
    decoration = l1.get("decoration", {})
    freq = decoration.get("moderation") or decoration.get("frequency", "none")
    score += {"none": 0, "sparse": 1, "moderate": 2, "rich": 3}.get(freq, 0)
    # image_strategy → 0-3
    images = l1.get("images", {})
    strategy = images.get("narrative_role", {})
    total_imgs = images.get("total", 0)
    if total_imgs == 0:
        score += 0
    elif total_imgs <= 5:
        score += 1
    elif total_imgs <= 15:
        score += 2
    else:
        score += 3
    # images per page density → 0-2
    total_pages = source_data.get("pages", 1) or 1
    img_ratio = total_imgs / max(total_pages, 1)
    if img_ratio >= 2:
        score += 2
    elif img_ratio >= 1:
        score += 1
    return min(score, 10)

def map_layout_to_visual_style(l1):
    """L1.layouts → 注入点 #10 Visual Style"""
    layouts = l1.get("layouts", {})
    dominant = layouts.get("dominant_style", "")
    # composition_distribution 是 dict 如 {"grid": 11, "asymmetric": 4, ...}
    compositions = layouts.get("composition_distribution", {})
    composition_keys = list(compositions.keys())
    
    # 映射到 ppt-master 18 种视觉风格
    STYLE_MAP = {
        "text-heavy": "editorial",
        "visual-showcase": "glassmorphism",
        "data-driven": "editorial",
        "balanced": "soft-rounded",
        "minimal": "swiss-minimal",
        "dark": "dark-tech",
        "corporate": "soft-rounded",  # corporate→有渐变装饰的商务风,非极简
    }

    recommended_style = STYLE_MAP.get(dominant, "editorial")
    
    result = {
        "injection_point": 10,
        "field": "visual_style",
        "dna_layout_style": dominant,
        "recommended_style": recommended_style,
        "composition_distribution": compositions,
        "source": "L1.layouts",
        "note": f"DNA 主导布局风格 '{dominant}' → 推荐视觉风格 '{recommended_style}'"
    }
    return result

def map_narrative_to_mode(l2):
    """L2.narrative_mode → 注入点 #9 Mode"""
    mode_map = {
        "pyramid": "pyramid",       # 金字塔论证
        "briefing": "briefing",     # 简报
        "narrative": "narrative",   # 故事叙述
        "showcase": "showcase",     # 展示
        "instructional": "instructional",  # 教学
        "scqa": "pyramid",          # SCQA → 金字塔
    }
    
    narrative_mode = l2.get("narrative_mode", "briefing")
    recommended = mode_map.get(narrative_mode, "briefing")
    
    result = {
        "injection_point": 9,
        "field": "mode",
        "dna_narrative_mode": narrative_mode,
        "recommended_mode": recommended,
        "scqa_used": l2.get("scqa_used", False),
        "scqa_position": l2.get("scqa_position", ""),
        "scqa_intensity": l2.get("scqa_intensity", ""),
        "source": "L2.narrative_mode",
    }
    return result

def map_audience_to_injection(l3):
    """L3.audience_hypothesis → 注入点 #8 Audience"""
    audience = l3.get("audience_hypothesis", {})
    
    result = {
        "injection_point": 8,
        "field": "audience",
        "target": audience.get("target", ""),
        "term_level": audience.get("term_level", ""),
        "background_setup": audience.get("background_setup", ""),
        "persuasion_strategy": audience.get("persuasion_strategy", ""),
        "has_cta": audience.get("has_cta", False),
        "source": "L3.audience_hypothesis",
        "note": "从 DNA 提取的受众假设——自动填充八确认的受众字段"
    }
    return result

def map_images_to_strategy(l1, l3):
    """L1.images + L3.image_argument_roles → 注入点 #14 Images"""
    images = l1.get("images", {})
    img_roles = l3.get("image_argument_roles", {})
    
    # 图片总数: images.total (int)
    total_images = images.get("total", 0)
    # 图片类型: images.types (list of strings, not dict)
    image_types = images.get("types", [])
    # 图片论证角色: images.narrative_role (dict with atmosphere/argument/evidence/decorative counts)
    narrative_roles = images.get("narrative_role", {})
    
    # 判断图片策略
    # image_types 是 list 非 dict——直接用 total_images 判断
    if total_images == 0:
        strategy = "none"
    elif narrative_roles.get("atmosphere", 0) / max(total_images, 1) > 0.5:
        strategy = "ai"  # 氛围图多 → AI 生成
    elif narrative_roles.get("evidence", 0) / max(total_images, 1) > 0.5:
        strategy = "user"  # 证据图多 → 用户提供
    else:
        strategy = "mixed"
    
    result = {
        "injection_point": 14,
        "field": "images",
        "recommended_strategy": strategy,
        "image_type_distribution": image_types,
        "narrative_role_distribution": narrative_roles,
        "total_images": total_images,
        "source": "L1.images + L3.image_argument_roles",
    }
    return result

def map_icons_from_decoration(l1):
    """L1.decoration → 注入点 #13 Icons"""
    decoration = l1.get("decoration", {})
    
    # 从 decoration 现有字段推导装饰类型（raw.json 无 types_used 和 frequency 字段）
    deco_types = []
    if decoration.get("icons_pct", 0) > 0.3:
        deco_types.append("icons")
    if decoration.get("geometric_shapes_pct", 0) > 0.3:
        deco_types.append("geometric")
    if decoration.get("dividers_pct", 0) > 0.3:
        deco_types.append("dividers")
    if decoration.get("callout_boxes_pct", 0) > 0.3:
        deco_types.append("callout_boxes")
    if not deco_types:
        deco_types = ["geometric"]  # fallback
    
    deco_frequency = decoration.get("moderation", "moderate")
    
    # 装饰类型 → 图标库建议
    ICON_STYLE_MAP = {
        "geometric": "phosphor",     # 几何 → 简洁现代
        "icons": "phosphor",         # 图标重 → phosphor
        "dividers": "lucide",        # 分隔线 → 柔和
        "callout_boxes": "material", # 标注框 → Material
    }
    
    dominant_deco = deco_types[0]
    icon_style = ICON_STYLE_MAP.get(dominant_deco, "lucide")
    
    result = {
        "injection_point": 13,
        "field": "icons",
        "recommended_icon_style": icon_style,
        "decoration_types": deco_types,
        "decoration_frequency": deco_frequency,
        "source": "L1.decoration",
    }
    return result

def map_density_to_page_count(l2, l3):
    """L2.chapter_density + L3.density_by_role → 注入点 #7 Page Count"""
    chapter_density = l2.get("chapter_density", {})
    density_by_role = l3.get("density_by_role", {})
    
    # 从 chapters 列表推导（raw.json 无 total_chapters 和 avg_pages_per_chapter 字段）
    chapters = chapter_density.get("chapters", [])
    total_chapters = len(chapters)
    avg_pages_per_chapter = round(sum(c.get("pages", 1) for c in chapters) / max(total_chapters, 1))
    
    result = {
        "injection_point": 7,
        "field": "page_count",
        "reference_total_pages": total_chapters * avg_pages_per_chapter,
        "chapter_density": chapter_density,
        "density_by_role": density_by_role,
        "source": "L2.chapter_density + L3.density_by_role",
        "note": "仅供参考——实际页数由用户话题决定"
    }
    return result

def map_charts_to_variant(l1):
    """L1.charts → 执行器变体选择（补充注入点 #22）"""
    charts = l1.get("charts", {})
    
    chart_count = charts.get("total_charts", 0)
    chart_usage = charts.get("usage", {})
    chart_type_list = [k for k, v in chart_usage.items() if isinstance(v, (int, float)) and v > 0]
    
    if chart_count == 0:
        variant = "通用型"
    elif chart_count > 5:
        variant = "顶级专业咨询型"
    else:
        variant = "咨询数据可视化型"
    
    result = {
        "injection_point": "supplement_22",
        "field": "executor_variant",
        "recommended_variant": variant,
        "chart_count": chart_count,
        "chart_types": chart_type_list,
        "source": "L1.charts",
    }
    return result

# ── 主流程 ──

# ── 视觉DNA描述 ──

def _pick_reference_pages(l2, source_data):
    """从 page_role_sequence 中选3-5张关键参考页：封面+1张argument+1张evidence+1张section_divider+收尾。"""
    page_roles = l2.get("page_role_sequence", [])
    total = source_data.get("pages", 1) or 1
    selected = {}
    for p in page_roles:
        if isinstance(p, dict):
            role = p.get("role", "")
            page = p.get("page", 0)
            if role == "cover" and "cover" not in selected:
                selected["cover"] = page
            elif role == "argument" and "argument" not in selected:
                selected["argument"] = page
            elif role == "evidence" and "evidence" not in selected:
                selected["evidence"] = page
            elif role in ("section_divider", "chapter") and "divider" not in selected:
                selected["divider"] = page
            elif role == "closing" and "closing" not in selected:
                selected["closing"] = page
        if len(selected) >= 5:
            break
    if len(selected) < 3 and total >= 3:
        # Fallback: pick evenly-spaced pages
        step = max(1, total // 4)
        for pg in range(1, total + 1, step):
            if len(selected) >= 4:
                break
            selected[f"page_{pg}"] = pg
    return selected

def build_style_description(l1, l2, source_data):
    """从L1+L2合成800-1200字视觉DNA描述，直接灌Executor prompt。"""
    lines = []
    colors = l1.get("colors", {})
    palette = colors.get("hex_values", colors.get("palette", []))
    primary = secondary = bg = "#FFFFFF"
    for c in palette:
        if c.get("role") == "primary": primary = c.get("hex", "")
        elif c.get("role") == "secondary": secondary = c.get("hex", "")
        elif c.get("role") == "background": bg = c.get("hex", "")
    primary = primary or "#0091BC"
    secondary = secondary or "#B10B7D"
    bg = bg or "#FFFFFF"

    gradient = l1.get("gradient", {})
    grad_pages = gradient.get("gradient_pages", 0)
    total_pages = source_data.get("pages", 1) or 1
    grad_pct = grad_pages / max(total_pages, 1)
    if grad_pct > 0.7:
        lines.append(f"Full-bleed gradient background on {int(grad_pct*100)}% pages: diagonal 135deg, {primary} to deep navy. Applied to every content page.")
    elif grad_pct > 0.3:
        lines.append(f"Mixed gradient usage ({int(grad_pct*100)}% pages): full-bleed on dividers, header-bar on content pages.")
    elif grad_pct > 0:
        lines.append(f"Gradient only on section divider pages ({int(grad_pct*100)}% pages).")
    else:
        lines.append("No gradients. Flat solid backgrounds throughout.")

    layouts = l1.get("layouts", {})
    compositions = layouts.get("composition_distribution", {})
    if compositions:
        comp_str = " / ".join(f"{k}:{v}" for k, v in sorted(compositions.items(), key=lambda x: -x[1])[:3])
        lines.append(f"Layout distribution: {comp_str}.")

    decoration = l1.get("decoration", {})
    freq = decoration.get("moderation") or decoration.get("frequency", "moderate")
    lines.append(f"Card style: rectangular, rx=4, bg #F4F8FC, top 4px colored accent bar. Decoration density: {freq}.")

    fonts = l1.get("fonts", {})
    title_size = int(float(str(fonts.get("title_size_pt", "28")).replace("pt","").strip()))
    body_size = int(float(str(fonts.get("body_size_pt", "16")).replace("pt","").strip()))
    lines.append(f"Typography: Microsoft YaHei. Title {title_size}px bold, body {body_size}px regular. Hero numbers 44-56px bold {primary}.")

    images = l1.get("images", {})
    total_imgs = images.get("total", 0)
    img_roles = images.get("narrative_role", {})
    if total_imgs > 0:
        role_str = " / ".join(f"{k}:{v}" for k, v in img_roles.items() if v)
        lines.append(f"Images: {total_imgs} total ({role_str}). Full-bleed hero or half-column embed. Semi-transparent gradient overlay for text legibility on image backgrounds.")

    deco_types = decoration.get("types", decoration.get("decoration_types", []))
    if deco_types:
        lines.append(f"Decorations: {', '.join(deco_types[:4])}. Positioned at card tops, title-left, or divider side-bars.")

    lines.append("Icons: Phosphor regular, 24-32px, colored with primary or accent HEX.")
    lines.append("Section dividers: deep full-bleed gradient background, white 48px centered title, 20px subtitle below, 8px gradient vertical bar on left edge.")
    
    rhythm = l2.get("argument_rhythm", "")
    if rhythm:
        lines.append(f"Narrative rhythm: {rhythm}. Dense data pages alternate with breathing transition pages.")

    page_roles = l2.get("page_role_sequence", [])
    if page_roles:
        role_summary = []
        for p in page_roles[:6]:
            if isinstance(p, dict):
                role_summary.append(f"P{p.get('page','?')}:{p.get('role','?')}")
        if role_summary:
            lines.append(f"Page role sequence (first 6): {', '.join(role_summary)}.")

    return "\n".join(lines)

def build_injection_manifest(raw_json_path, output_path=None):
    """从 raw.json 构建完整的注入清单"""
    
    with open(raw_json_path) as f:
        data = json.load(f)
    
    # Schema 校验——阻断不合规的 raw.json
    errors, warnings = validate(data)
    if errors:
        print(f"❌ Schema 校验失败 ({len(errors)} 错误):", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        sys.exit(1)
    if warnings:
        print(f"⚠️ Schema 警告 ({len(warnings)}):", file=sys.stderr)
        for w in warnings:
            print(f"  {w}", file=sys.stderr)
    
    l1 = data.get("l1_surface", {})
    l2 = data.get("l2_structure", {})
    l3 = data.get("l3_semantics", {})
    source = data.get("source", {})
    
    manifest = {
        "meta": {
            "generated_at": "",  # 由调用方填充
            "source_file": source.get("file", ""),
            "source_pages": source.get("pages", 0),
            "dna_version": "v8",
        },
        "injections": {
            # 八项确认层
            "audience": map_audience_to_injection(l3),     #8
            "mode": map_narrative_to_mode(l2),              #9
            "visual_style": map_layout_to_visual_style(l1),  #10
            "color": map_colors_to_injection(l1),            #11
            "typography": map_fonts_to_injection(l1),        #12
            "icons": map_icons_from_decoration(l1),          #13
            "images": map_images_to_strategy(l1, l3),        #14
            "page_count": map_density_to_page_count(l2, l3), #7
            # 补充
            "executor_variant": map_charts_to_variant(l1),   #supplement_22
        },
        "design_preferences": {
            "argument_rhythm": l2.get("argument_rhythm", ""),
            "title_style": l2.get("title_style", {}),
            "cover_strategy": l2.get("cover_strategy", {}),
            "closing_strategy": l2.get("closing_strategy", {}),
            "page_role_sequence": l2.get("page_role_sequence", []),
            "gradient_used": l1.get("gradient", {}).get("gradient_used", False),
            "visual_density": compute_visual_density(l1, l2, source),
            "style_description": build_style_description(l1, l2, source),
            "reference_pages": _pick_reference_pages(l2, source),
            "contrast_level": l1.get("gradient", {}).get("contrast_strategy", ""),
            "source": "L1+L2 cross-section",
        }
    }
    
    if output_path:
        with open(output_path, 'w') as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
        print(f"✅ 注入清单 → {output_path}")
    
    return manifest


def print_injection_summary(manifest):
    """打印注入清单摘要"""
    inj = manifest["injections"]
    prefs = manifest["design_preferences"]
    
    print(f"""
╔══════════════════════════════════════╗
║     DNA → PPT Master 注入清单       ║
╠══════════════════════════════════════╣
║ 源文件: {manifest['meta']['source_file'][:50]}
║ 源页数: {manifest['meta']['source_pages']}
╠══════════════════════════════════════╣
║ #8  受众:     {inj['audience'].get('target','?')} ({inj['audience'].get('persuasion_strategy','')})
║ #9  叙事模式: {inj['mode']['dna_narrative_mode']} → {inj['mode']['recommended_mode']}
║ #10 视觉风格: {inj['visual_style']['dna_layout_style']} → {inj['visual_style']['recommended_style']}
║    组成分布: {str(inj['visual_style'].get('composition_distribution',{}))[:60]}
║ #11 配色:     {inj['color']['primary']}
║ #12 字体:     {inj['typography']['title_font']} / {inj['typography']['body_font']}
║ #13 图标:     {inj['icons']['recommended_icon_style']}
║ #14 图片:     {inj['images']['recommended_strategy']} ({inj['images']['total_images']}张)
║ #7  参考页数: {inj['page_count']['reference_total_pages']}
║ #22 执行器:   {inj['executor_variant']['recommended_variant']}
╠══════════════════════════════════════╣
║ 叙事节奏: {prefs['argument_rhythm']}
║ 封面策略: {str(prefs.get('cover_strategy',{}))[:80]}...
║ 结尾策略: {str(prefs.get('closing_strategy',{}))[:80]}...
║ 渐变:     {'是' if prefs.get('gradient_used', False) else '否'}  |  视觉密度: {prefs.get('visual_density', '?')}/10
║ 对比度:   {prefs['contrast_level']}
╚══════════════════════════════════════╝
""")


# ── CLI ──

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <dna-raw.json> [--output injection.json] [--summary]")
        sys.exit(1)
    
    raw_path = sys.argv[1]
    output_path = None
    
    for i, arg in enumerate(sys.argv):
        if arg == "--output" and i + 1 < len(sys.argv):
            output_path = sys.argv[i + 1]
    
    manifest = build_injection_manifest(raw_path, output_path)
    
    if "--summary" in sys.argv:
        print_injection_summary(manifest)
