
#!/usr/bin/env python3
"""
PPT Design DNA Cross-Comparer — N dna.md → merged dna.md
Usage: python ppt-dna-compare.py dna1.md dna2.md [dna3.md ...] [--output merged.md]

Finds common design preferences across multiple PPTs and identifies scene-specific differences.
"""

import sys, re, json, os
from collections import defaultdict

# ── Helpers ──
def progress(msg):
    print(f"[ppt-dna-compare] {msg}", file=sys.stderr, flush=True)

def parse_dna_md(filepath):
    """Parse a dna.md file into structured sections."""
    with open(filepath) as f:
        content = f.read()

    data = {"_file": os.path.basename(filepath), "_pages": 0, "_input_type": "unknown"}

    # Extract header info
    m = re.search(r'来源：(.+?) \| 页数：(\d+)页 \| 输入类型：(\S+)', content)
    if m:
        data["_file"] = m.group(1)
        data["_pages"] = int(m.group(2))
        data["_input_type"] = m.group(3)

    # Extract overview table
    overview = {}
    table_matches = re.findall(r'\|\s*(\S+?)\s*\|\s*(.+?)\s*\|\s*(\S+?)\s*\|', content)
    for key, val, conf in table_matches:
        key_clean = key.strip()
        if key_clean in ('叙事模式', '标题风格', '论证节奏', '章节密度', '受众假设', '内容密度'):
            overview[key_clean] = val.strip()
    data["overview"] = overview

    # Extract color HEX values
    colors = []
    for m in re.finditer(r'\|\s*(主色|辅助色|强调色|背景色|文字色)\s*\|\s*(#[0-9A-Fa-f]{6})\s*\|\s*(\d+%)\s*\|\s*(\S+)\s*\|', content):
        colors.append({"role": m.group(1), "hex": m.group(2), "coverage": m.group(3)})
    data["colors"] = colors

    # Extract font names
    fonts = {}
    for m in re.finditer(r'\|\s*(封面标题|页标题|正文|数据标注)\s*\|\s*(\S+?)\s*\|\s*([\d.]+)pt\s*\|\s*(\S+)\s*\|', content):
        fonts[m.group(1)] = {"name": m.group(2), "size": m.group(3), "weight": m.group(4)}
    data["fonts"] = fonts

    # Extract narrative mode
    m = re.search(r'\|\s*模式\s*\|\s*(\S+)\s*\|', content)
    if m:
        data["narrative_mode"] = m.group(1)

    # Extract title style percentages
    m = re.search(r'\|\s*判断句.*?\|\s*(\d+%)\s*\|', content)
    if m:
        data["judgment_pct"] = m.group(1)

    # Extract argument rhythm
    m = re.search(r'\|\s*节奏类型\s*\|\s*(\S+)\s*\|', content)
    if m:
        data["argument_rhythm"] = m.group(1)

    # Extract audience
    m = re.search(r'\|\s*目标受众\s*\|\s*(\S+)\s*\|', content)
    if m:
        data["audience"] = m.group(1)

    # Extract decoration info
    m = re.search(r'\|\s*装饰性质\s*\|\s*(\S+)\s*\|', content)
    if m:
        data["deco_nature"] = m.group(1)

    return data

# ── Cross-Compare Logic ──
def compare(all_data):
    """Compare N parsed DNA dicts, find common and different features."""
    n = len(all_data)
    if n < 2:
        return {"error": "Need at least 2 DNA files for comparison"}

    result = {"sources": [], "common_l1": [], "common_l2": [], "common_l3": [], "differences": []}

    # Source list
    for d in all_data:
        result["sources"].append({
            "file": d["_file"],
            "pages": d["_pages"],
            "input_type": d["_input_type"],
        })

    # ── L1 Common: Colors ──
    color_hexes = defaultdict(list)
    for d in all_data:
        for c in d.get("colors", []):
            color_hexes[c["hex"]].append(d["_file"])

    for hex_val, files in color_hexes.items():
        if len(files) >= 2:
            result["common_l1"].append(f"配色 {hex_val} — {len(files)}/{n} 份共享")
        elif len(files) == 1:
            # Find which role
            for d in all_data:
                for c in d.get("colors", []):
                    if c["hex"] == hex_val:
                        result["differences"].append({
                            "source": files[0],
                            "layer": "L1",
                            "feature": f"配色 {c['role']}={hex_val}",
                            "value": f"{c['role']}: {hex_val} ({c['coverage']})",
                            "reason": "单份特有配色"
                        })

    # ── L1 Common: Fonts ──
    font_names = defaultdict(list)
    for d in all_data:
        for role, finfo in d.get("fonts", {}).items():
            font_names[finfo["name"]].append(d["_file"])

    for fname, files in font_names.items():
        if len(files) >= 2 and fname not in ("未知", "null", "N/A"):
            result["common_l1"].append(f"字体 {fname} — {len(files)}/{n} 份共享")

    # ── L1 Common: Decoration nature ──
    deco_natures = defaultdict(list)
    for d in all_data:
        dn = d.get("deco_nature", "")
        if dn and dn not in ("N/A", "null", ""):
            deco_natures[dn].append(d["_file"])
    for nature, files in deco_natures.items():
        if len(files) >= 2:
            result["common_l1"].append(f"装饰性质={nature} — {len(files)}/{n} 份共享")
        elif len(files) == 1:
            result["differences"].append({
                "source": files[0],
                "layer": "L1",
                "feature": "装饰性质",
                "value": nature,
                "reason": "单份特有"
            })

    # ── L2 Common: Narrative mode ──
    modes = defaultdict(list)
    for d in all_data:
        nm = d.get("narrative_mode", "")
        if nm and nm not in ("N/A", "null", ""):
            modes[nm].append(d["_file"])
    for mode, files in modes.items():
        if len(files) >= 2:
            result["common_l2"].append(f"叙事模式={mode} — {len(files)}/{n} 份共享")
        elif len(files) == 1:
            result["differences"].append({
                "source": files[0],
                "layer": "L2",
                "feature": "叙事模式",
                "value": mode,
                "reason": "单份特有叙事模式"
            })

    # ── L2 Common: Argument rhythm ──
    rhythms = defaultdict(list)
    for d in all_data:
        ar = d.get("argument_rhythm", "")
        if ar and ar not in ("N/A", "null", ""):
            rhythms[ar].append(d["_file"])
    for rhythm, files in rhythms.items():
        if len(files) >= 2:
            result["common_l2"].append(f"论证节奏={rhythm} — {len(files)}/{n} 份共享")
        elif len(files) == 1:
            result["differences"].append({
                "source": files[0],
                "layer": "L2",
                "feature": "论证节奏",
                "value": rhythm,
                "reason": "单份特有"
            })

    # ── L3 Common: Audience ──
    audiences = defaultdict(list)
    for d in all_data:
        aud = d.get("audience", "")
        if aud and aud not in ("N/A", "null", ""):
            audiences[aud].append(d["_file"])
    for aud, files in audiences.items():
        if len(files) >= 2:
            result["common_l3"].append(f"受众={aud} — {len(files)}/{n} 份共享")
        elif len(files) == 1:
            result["differences"].append({
                "source": files[0],
                "layer": "L3",
                "feature": "受众假设",
                "value": aud,
                "reason": "单份特有受众"
            })

    return result

# ── Output Formatter ──
def format_output(comparison, all_data):
    """Format comparison result as merged dna.md."""
    sources = comparison.get("sources", [])
    common_l1 = comparison.get("common_l1", [])
    common_l2 = comparison.get("common_l2", [])
    common_l3 = comparison.get("common_l3", [])
    diffs = comparison.get("differences", [])

    lines = []
    lines.append("# $USER PPT 设计 DNA（多 PPT 交叉对比）")
    lines.append("")
    lines.append(f"> 交叉对比日期：2026-06-24 | 对比 {len(sources)} 份 PPT")
    lines.append("")

    # Source list
    lines.append("## 历史风格来源")
    lines.append("")
    lines.append("| 来源 | 页数 | 输入 | 叙事模式 | 受众 |")
    lines.append("|------|:--:|------|------|------|")
    for i, s in enumerate(sources):
        d = all_data[i]
        lines.append(f"| {s['file']} | {s['pages']}页 | {s['input_type']} | {d.get('narrative_mode', 'N/A')} | {d.get('audience', 'N/A')} |")
    lines.append("")

    # L1 Common
    lines.append("## L1 稳定视觉偏好（≥2 份 PPT 共有）")
    lines.append("")
    if common_l1:
        for item in common_l1:
            lines.append(f"- {item}")
    else:
        lines.append("- 无——两份 PPT 视觉差异较大")
    lines.append("")

    # L2 Common
    lines.append("## L2 稳定叙事偏好（≥2 份 PPT 共有）")
    lines.append("")
    if common_l2:
        for item in common_l2:
            lines.append(f"- {item}")
    else:
        lines.append("- 无——两份 PPT 叙事模式不同")
    lines.append("")

    # L3 Common
    lines.append("## L3 稳定内容偏好（≥2 份 PPT 共有）")
    lines.append("")
    if common_l3:
        for item in common_l3:
            lines.append(f"- {item}")
    else:
        lines.append("- 无——两份 PPT 受众/内容策略不同")
    lines.append("")

    # Differences
    lines.append("## 场景差异（单份特有）")
    lines.append("")
    if diffs:
        lines.append("| 来源 | 层 | 特征 | 值 | 原因推断 |")
        lines.append("|------|:--:|------|-----|------|")
        for diff in diffs:
            lines.append(f"| {diff['source']} | {diff['layer']} | {diff['feature']} | {diff['value']} | {diff['reason']} |")
    else:
        lines.append("无——两份 PPT 设计 DNA 高度一致")
    lines.append("")

    return "\n".join(lines)

# ── Main ──
def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} dna1.md dna2.md [dna3.md ...] [--output merged.md]", file=sys.stderr)
        sys.exit(1)

    args = [a for a in sys.argv[1:]]
    output_path = None
    for i, arg in enumerate(args):
        if arg == '--output' and i + 1 < len(args):
            output_path = args[i + 1]
            args.pop(i)
            args.pop(i)
            break

    if output_path is None:
        output_path = "/tmp/ppt-dna-merged.md"

    dna_files = args
    progress(f"输入: {len(dna_files)} 份 DNA → 输出: {output_path}")

    # Parse all DNA files
    all_data = []
    for f in dna_files:
        progress(f"  解析: {os.path.basename(f)}")
        all_data.append(parse_dna_md(f))

    # Compare
    progress("交叉对比...")
    comparison = compare(all_data)

    # Format
    merged = format_output(comparison, all_data)

    # Write
    with open(output_path, 'w') as f:
        f.write(merged)

    progress(f"✅ 对比完成 → {output_path}")
    progress(f"   共同偏好: L1={len(comparison.get('common_l1',[]))} L2={len(comparison.get('common_l2',[]))} L3={len(comparison.get('common_l3',[]))}")
    progress(f"   场景差异: {len(comparison.get('differences',[]))} 项")
    print(output_path)

if __name__ == '__main__':
    main()
