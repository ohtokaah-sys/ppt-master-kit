#!/usr/bin/env python3
"""
DNA Schema — raw.json 的合约层。

消费侧脚本顶部调用 validate(raw_data) → 逐字段校验。
新增 DNA 字段时修改此文件 + 供给侧 extract.py，消费侧自动受保护。

用法：
    from dna_schema import validate, sget
    with open("raw.json") as f:
        data = json.load(f)
    errors = validate(data)
    if errors:
        print("⚠️ Schema 校验失败:", errors)
        sys.exit(1)
    total_img = sget(data, "l1_surface.images.total", 0)
"""

import json, sys
from pathlib import Path

# ── Schema 定义 ──
# 格式：{ "key": {"type": type_or_tuple, "required": bool, "min": int|null, "note": str} }
# type 可以是 type 或 (type1, type2) 表示多态
# required=True 的字段缺失 → 报错；required=False → 缺失仅警告

SCHEMA = {
    # ── Source ──
    "source.file":             {"type": str, "required": True},
    "source.full_path":        {"type": str, "required": True},
    "source.pages":            {"type": int, "required": True, "min": 1},
    "source.input_type":       {"type": str, "required": True},

    # ── L1: Colors ──
    "l1_surface.colors":                     {"type": dict, "required": True},
    "l1_surface.colors.hex_values":           {"type": list, "required": True},
    "l1_surface.colors.hex_values[*].role":   {"type": str, "required": True},
    "l1_surface.colors.hex_values[*].hex":    {"type": str, "required": True},
    "l1_surface.colors.hex_values[*].coverage": {"type": (int, float), "required": True},
    "l1_surface.colors.hex_values[*].confidence": {"type": str, "required": False},
    "l1_surface.colors.usage_rules":         {"type": dict, "required": False},
    "l1_surface.colors.observed_names":       {"type": list, "required": False},
    "l1_surface.colors.confidence":           {"type": str, "required": False},

    # ── L1: Fonts ──
    "l1_surface.fonts":                      {"type": dict, "required": True},
    "l1_surface.fonts.title":                {"type": dict, "required": True},
    "l1_surface.fonts.title.name":           {"type": (str, type(None)), "required": True},
    "l1_surface.fonts.title.size":           {"type": (int, float, type(None)), "required": True},
    "l1_surface.fonts.title.weight":         {"type": (str, type(None)), "required": True},
    "l1_surface.fonts.body":                 {"type": dict, "required": True},
    "l1_surface.fonts.body.name":            {"type": (str, type(None)), "required": True},
    "l1_surface.fonts.body.size":            {"type": (int, float, type(None)), "required": True},
    "l1_surface.fonts.body.weight":          {"type": (str, type(None)), "required": True},
    "l1_surface.fonts.caption":              {"type": dict, "required": True},
    "l1_surface.fonts.caption.name":         {"type": (str, type(None)), "required": True},
    "l1_surface.fonts.caption.size":         {"type": (int, float, type(None)), "required": True},
    "l1_surface.fonts.caption.weight":       {"type": (str, type(None)), "required": True},
    "l1_surface.fonts.ratio_title_body":     {"type": (int, float, type(None)), "required": False},
    "l1_surface.fonts.confidence":           {"type": str, "required": False},

    # ── L1: Master ──
    "l1_surface.master":                     {"type": dict, "required": True},
    "l1_surface.master.layouts_used":        {"type": list, "required": True},
    "l1_surface.master.total_available":     {"type": int, "required": True},
    "l1_surface.master.footer_consistency":  {"type": (str, type(None)), "required": False},
    "l1_surface.master.manual_edits_detected": {"type": (str, type(None)), "required": False},
    "l1_surface.master.confidence":          {"type": str, "required": False},

    # ── L1: Charts ──
    "l1_surface.charts":                     {"type": dict, "required": True},
    "l1_surface.charts.usage":               {"type": dict, "required": True},
    "l1_surface.charts.usage.bar":           {"type": (int, float), "required": True},
    "l1_surface.charts.usage.line":          {"type": (int, float), "required": True},
    "l1_surface.charts.usage.pie":           {"type": (int, float), "required": True},
    "l1_surface.charts.usage.radar":         {"type": (int, float), "required": True},
    "l1_surface.charts.usage.area":          {"type": (int, float), "required": True},
    "l1_surface.charts.usage.scatter":       {"type": (int, float), "required": True},
    "l1_surface.charts.usage.table":         {"type": (int, float), "required": True},
    "l1_surface.charts.usage.bullet":        {"type": (int, float), "required": True},
    "l1_surface.charts.never_use":           {"type": list, "required": False},
    "l1_surface.charts.total_charts":        {"type": int, "required": True},
    "l1_surface.charts.has_title":           {"type": int, "required": True},
    "l1_surface.charts.has_source_citation": {"type": int, "required": True},
    "l1_surface.charts.grid_visible":        {"type": int, "required": True},
    "l1_surface.charts.data_labels":         {"type": str, "required": False},
    "l1_surface.charts.legend_position":     {"type": str, "required": False},
    "l1_surface.charts.standalone":          {"type": int, "required": False},
    "l1_surface.charts.line_style":          {"type": str, "required": False},
    "l1_surface.charts.confidence":          {"type": str, "required": False},

    # ── L1: Images ──
    "l1_surface.images":                     {"type": dict, "required": True},
    "l1_surface.images.total":               {"type": int, "required": True},
    "l1_surface.images.types":               {"type": list, "required": True},
    "l1_surface.images.narrative_role":      {"type": dict, "required": True},
    "l1_surface.images.narrative_role.atmosphere": {"type": int, "required": True},
    "l1_surface.images.narrative_role.argument":   {"type": int, "required": True},
    "l1_surface.images.narrative_role.evidence":   {"type": int, "required": True},
    "l1_surface.images.narrative_role.decorative": {"type": int, "required": True},
    "l1_surface.images.positions":           {"type": list, "required": False},
    "l1_surface.images.confidence":          {"type": str, "required": False},

    # ── L1: Decoration ──
    "l1_surface.decoration":                 {"type": dict, "required": True},
    "l1_surface.decoration.icons_pct":       {"type": (int, float), "required": True},
    "l1_surface.decoration.dividers_pct":    {"type": (int, float), "required": True},
    "l1_surface.decoration.geometric_shapes_pct": {"type": (int, float), "required": True},
    "l1_surface.decoration.callout_boxes_pct":    {"type": (int, float), "required": True},
    "l1_surface.decoration.moderation":      {"type": str, "required": True},
    "l1_surface.decoration.natures":         {"type": list, "required": False},
    "l1_surface.decoration.confidence":      {"type": str, "required": False},

    # ── L1: Layouts ──
    "l1_surface.layouts":                    {"type": dict, "required": True},
    "l1_surface.layouts.dominant_style":     {"type": (str, type(None)), "required": True},
    "l1_surface.layouts.dominant_composition": {"type": (str, type(None)), "required": True},
    "l1_surface.layouts.composition_distribution": {"type": dict, "required": True},
    "l1_surface.layouts.style_distribution": {"type": dict, "required": True},
    "l1_surface.layouts.text_image_ratio":   {"type": dict, "required": True},
    "l1_surface.layouts.cover_style":        {"type": (str, type(None)), "required": False},
    "l1_surface.layouts.page_role_distribution": {"type": dict, "required": True},
    "l1_surface.layouts.total_analyzed":     {"type": int, "required": False},
    "l1_surface.layouts.confidence":         {"type": str, "required": False},

    # ── L1: Hierarchy ──
    "l1_surface.hierarchy":                  {"type": dict, "required": True},
    "l1_surface.hierarchy.hierarchy_type":   {"type": str, "required": True},
    "l1_surface.hierarchy.avg_title_body_ratio": {"type": (int, float, type(None)), "required": True},
    "l1_surface.hierarchy.per_page":         {"type": list, "required": True},

    # ── L1: Grid ──
    "l1_surface.grid":                       {"type": dict, "required": True},
    "l1_surface.grid.detected_columns":      {"type": int, "required": True},
    "l1_surface.grid.column_positions":      {"type": list, "required": True},
    "l1_surface.grid.detected_rows":         {"type": int, "required": True},
    "l1_surface.grid.row_positions":         {"type": list, "required": True},
    "l1_surface.grid.has_grid":              {"type": bool, "required": True},
    "l1_surface.grid.total_shapes_analyzed": {"type": int, "required": True},
    "l1_surface.grid.slide_size":            {"type": str, "required": False},

    # ── L1: Whitespace ──
    "l1_surface.whitespace":                 {"type": dict, "required": True},
    "l1_surface.whitespace.avg_whitespace":  {"type": (int, float), "required": True},
    "l1_surface.whitespace.breathing_room":  {"type": str, "required": True},
    "l1_surface.whitespace.per_page":        {"type": list, "required": True},

    # ── L1: Gradient ──
    "l1_surface.gradient":                   {"type": dict, "required": True},
    "l1_surface.gradient.gradient_used":     {"type": bool, "required": True},
    "l1_surface.gradient.gradient_pages":    {"type": int, "required": True},
    "l1_surface.gradient.contrast_strategy": {"type": (str, type(None)), "required": True},
    "l1_surface.gradient.confidence":        {"type": str, "required": False},

    # ── L1: Color Harmony ──
    "l1_surface.color_harmony":              {"type": dict, "required": True},
    "l1_surface.color_harmony.type":         {"type": str, "required": True},
    "l1_surface.color_harmony.score":        {"type": (int, float), "required": True},
    "l1_surface.color_harmony.avg_hue_distance": {"type": (int, float), "required": True},
    "l1_surface.color_harmony.hue_positions":    {"type": list, "required": False},
    "l1_surface.color_harmony.confidence":       {"type": str, "required": False},

    # ── L2: Narrative ──
    "l2_structure.narrative_mode":           {"type": str, "required": True},
    "l2_structure.scqa_used":                {"type": bool, "required": True},
    "l2_structure.scqa_position":            {"type": str, "required": True},
    "l2_structure.scqa_intensity":           {"type": str, "required": True},
    "l2_structure.title_style":              {"type": dict, "required": True},
    "l2_structure.title_style.judgment":     {"type": (int, float), "required": True},
    "l2_structure.title_style.topic":        {"type": (int, float), "required": True},
    "l2_structure.title_style.question":     {"type": (int, float), "required": True},
    "l2_structure.argument_rhythm":          {"type": str, "required": True},
    "l2_structure.max_consecutive_argument": {"type": int, "required": True},
    "l2_structure.max_consecutive_evidence": {"type": int, "required": True},
    "l2_structure.argument_rhythm_freq":     {"type": (int, float), "required": True},
    "l2_structure.chapter_density":          {"type": dict, "required": True},
    "l2_structure.chapter_density.type":     {"type": str, "required": True},
    "l2_structure.chapter_density.chapters": {"type": list, "required": True},
    "l2_structure.chapter_density.chapters[*].title": {"type": str, "required": True},
    "l2_structure.chapter_density.chapters[*].pages": {"type": int, "required": True},
    "l2_structure.page_role_sequence":       {"type": list, "required": True},
    "l2_structure.cover_strategy":           {"type": str, "required": True},
    "l2_structure.closing_strategy":         {"type": str, "required": True},
    "l2_structure.reverse_outline":          {"type": str, "required": True},
    "l2_structure.argument_hierarchy":       {"type": dict, "required": True},
    "l2_structure.argument_hierarchy.max_depth": {"type": int, "required": True},
    "l2_structure.argument_hierarchy.structure": {"type": str, "required": True},
    "l2_structure.argument_hierarchy.description": {"type": str, "required": True},
    "l2_structure.emotional_tone_sequence":  {"type": list, "required": True},

    # ── L3: Semantics ──
    "l3_semantics.data_framework":           {"type": dict, "required": True},
    "l3_semantics.data_framework.raw_numbers":   {"type": (int, float), "required": True},
    "l3_semantics.data_framework.percentages":   {"type": (int, float), "required": True},
    "l3_semantics.data_framework.comparisons":   {"type": (int, float), "required": True},
    "l3_semantics.data_framework.trends":        {"type": (int, float), "required": True},
    "l3_semantics.data_framework.attribution":   {"type": (int, float), "required": True},
    "l3_semantics.data_framework.forecast":      {"type": (int, float), "required": True},
    "l3_semantics.audience_hypothesis":      {"type": dict, "required": True},
    "l3_semantics.audience_hypothesis.target":   {"type": str, "required": True},
    "l3_semantics.audience_hypothesis.term_level": {"type": str, "required": True},
    "l3_semantics.audience_hypothesis.background_setup": {"type": str, "required": True},
    "l3_semantics.audience_hypothesis.persuasion_strategy": {"type": str, "required": True},
    "l3_semantics.audience_hypothesis.has_cta":  {"type": bool, "required": True},
    "l3_semantics.audience_hypothesis.confidence": {"type": str, "required": False},
    "l3_semantics.density_by_role":          {"type": dict, "required": True},
    "l3_semantics.density_by_role.cover":    {"type": int, "required": True},
    "l3_semantics.density_by_role.argument": {"type": int, "required": True},
    "l3_semantics.density_by_role.evidence": {"type": int, "required": True},
    "l3_semantics.density_by_role.section_divider": {"type": int, "required": True},
    "l3_semantics.density_by_role.closing":  {"type": int, "required": True},
    "l3_semantics.image_argument_roles":     {"type": dict, "required": True},
    "l3_semantics.image_argument_roles.atmosphere": {"type": int, "required": True},
    "l3_semantics.image_argument_roles.argument":   {"type": int, "required": True},
    "l3_semantics.image_argument_roles.evidence":   {"type": int, "required": True},
    "l3_semantics.image_argument_roles.decorative": {"type": int, "required": True},
    "l3_semantics.mece_assessment":          {"type": dict, "required": True},
    "l3_semantics.mece_assessment.is_mece":  {"type": bool, "required": True},
    "l3_semantics.mece_assessment.gaps":     {"type": list, "required": True},
    "l3_semantics.mece_assessment.overlaps": {"type": list, "required": True},
    "l3_semantics.mece_assessment.confidence": {"type": str, "required": False},
    "l3_semantics.sentence_fingerprint":     {"type": dict, "required": True},
    "l3_semantics.sentence_fingerprint.avg_sentence_length_cn": {"type": (int, float), "required": True},
    "l3_semantics.sentence_fingerprint.std_sentence_length":   {"type": (int, float), "required": True},
    "l3_semantics.sentence_fingerprint.total_sentences":       {"type": int, "required": True},
    "l3_semantics.sentence_fingerprint.total_cn_chars":        {"type": int, "required": True},
    "l3_semantics.sentence_fingerprint.style":  {"type": str, "required": True},

    # ── _skill_scores ──
    "_skill_scores":                         {"type": dict, "required": False},
    "_skill_scores.total":                   {"type": (int, float), "required": False},
    "_skill_scores.max":                     {"type": int, "required": False},
    "_skill_scores.rating":                  {"type": str, "required": False},

    # ── Internal metadata (not design DNA, must be in SCHEMA for reverse validation) ──
    "_output_path":                          {"type": str, "required": False},
    "_costs":                                {"type": dict, "required": False},
    "vision":                                {"type": dict, "required": False},
}


# ── Validation ──

# 访问追踪——sget() 每次调用记录已访问路径
_ACCESSED = set()
_TRACKING_ENABLED = False


def enable_tracking():
    """开启访问追踪（报告生成前调用）"""
    global _TRACKING_ENABLED, _ACCESSED
    _TRACKING_ENABLED = True
    _ACCESSED = set()


def disable_tracking():
    """关闭访问追踪"""
    global _TRACKING_ENABLED
    _TRACKING_ENABLED = False


def get_unused_report_fields():
    """
    返回 SCHEMA 中应出现在报告里但从未被 sget() 访问的字段。
    默认所有字段都是 report 字段，除非匹配排除模式。
    
    容器规则：如果某路径的子字段已被访问，则该路径也被视为覆盖
    （例如访问了 fonts.title.name → fonts 被覆盖，无需单独访问 fonts 整个 dict）
    
    调用时机：报告生成完成后。
    """
    EXCLUDE_PATTERNS = [
        '.confidence',      # 置信度标记（元数据）
        '._costs',          # API 成本追踪
        '.usage_rules',     # 空的占位符（等视觉分析填充）
        '.observed_names',  # 视觉分析原始标注名
        '.footer_consistency',  # 始终 null
        '.manual_edits_detected',  # 始终 null
        'source.full_path',  # 文件系统路径
        '.slide_size',      # 调试信息
    ]
    
    # 先收集所有已访问 + 被子访问覆盖的路径
    covered = set(_ACCESSED)
    for path in list(_ACCESSED):
        # 将路径的所有父路径标记为已覆盖
        parts = path.split('.')
        for i in range(1, len(parts)):
            parent = '.'.join(parts[:i])
            covered.add(parent)
    
    # 列表子元素覆盖：如果 hex_values 被访问了 → hex_values[*].role 也覆盖
    # 判断方式：SCHEMA 中有 path[*].child → 检查 path（去[*]）是否在 covered 中
    for path, spec in SCHEMA.items():
        if '[*]' in path:
            # 取父路径（去掉 [*] 及之后）
            bracket_idx = path.index('[*]')
            parent_list = path[:bracket_idx]
            if parent_list in covered:
                covered.add(path)
    
    unused = []
    for path, spec in SCHEMA.items():
        if spec.get("required", False) is False:
            continue
        if any(pattern in path for pattern in EXCLUDE_PATTERNS):
            continue
        if path not in covered:
            unused.append(f"  ❌ 未使用: {path}")
    return unused


def _resolve(data, path):
    """
    按点分隔路径取值。支持:
    - dict.key → 标准 dot 访问
    - dict.key[*].sub → 列表元素访问（检查第一个元素的结构）
    """
    parts = path.split(".")
    current = data
    for part in parts:
        if part.endswith("[*]"):
            key = part[:-3]  # 去掉 [*]
            if not isinstance(current, dict):
                return None, False
            current = current.get(key)
            if current is None:
                return None, False
            if isinstance(current, list) and len(current) > 0:
                current = current[0]  # 检查第一个元素
            else:
                return None, False
        elif isinstance(current, dict):
            current = current.get(part)
            if current is None:
                return None, False
        else:
            return None, False
    return current, True


def validate(data, strict=True):
    """
    逐字段校验 raw.json。
    strict=True: required 缺失 → 报错
    strict=False: required 缺失 → 仅警告
    返回 (errors, warnings) 列表。
    
    含反向校验：raw.json 中存在但 SCHEMA 中不存在的顶层键 → 报错。
    """
    errors = []
    warnings = []

    # ── 正向校验：SCHEMA → 数据 ──
    for path, spec in SCHEMA.items():
        expected_type = spec.get("type")
        required = spec.get("required", False)
        min_val = spec.get("min")

        value, exists = _resolve(data, path)

        if not exists:
            msg = f"缺失: {path}"
            if required:
                if strict:
                    errors.append(f"❌ {msg} (required)")
                else:
                    warnings.append(f"⚠️ {msg} (required, 非strict模式)")
            continue

        if expected_type is None:
            continue  # 无类型约束

        # 类型检查（None 值不检查类型——schema 允许 None）
        if value is None and type(None) in (expected_type if isinstance(expected_type, tuple) else (expected_type,)):
            continue

        type_ok = isinstance(value, expected_type) if not isinstance(expected_type, tuple) else isinstance(value, expected_type)
        if not type_ok:
            expected_names = expected_type.__name__ if not isinstance(expected_type, tuple) else "|".join(t.__name__ for t in expected_type)
            errors.append(f"❌ 类型错误: {path} — 期望 {expected_names}，实际 {type(value).__name__}")

        # 最小值检查
        if min_val is not None and isinstance(value, (int, float)) and value < min_val:
            errors.append(f"❌ 值越界: {path} — 最小值 {min_val}，实际 {value}")

    # ── 反向校验：数据 → SCHEMA（防止新增字段未注册） ──
    schema_prefixes = set()
    for path in SCHEMA:
        parts = path.split('.')
        schema_prefixes.add(parts[0])  # 顶层键
        # 也收集二级键（如 l1_surface.xxx）
        if len(parts) >= 2 and '[*]' not in parts[0]:
            schema_prefixes.add('.'.join(parts[:2]))
    
    # 检查 raw.json 顶层键
    raw_top_keys = set(data.keys())
    for key in raw_top_keys:
        if key not in schema_prefixes:
            errors.append(f"❌ 反向校验: raw.json 顶层键 '{key}' 不在 SCHEMA 中——extract.py 新增字段后未更新 SCHEMA")
    
    # 检查 L1 子键（只检查非 vision 的固定字段）
    l1 = data.get('l1_surface', {})
    for key in l1:
        path = f"l1_surface.{key}"
        if path not in schema_prefixes and key != 'word_counts':
            warnings.append(f"⚠️ 反向校验: l1_surface.{key} 不在 SCHEMA 中（可能新增字段）")

    return errors, warnings


def sget(data, path, default=None):
    """
    安全取值——先在 SCHEMA 中校验路径合法性，再从 data 取值。
    路径不在 SCHEMA 中 → 打印警告并返回 default。
    追踪模式下自动记录已访问路径。
    """
    if _TRACKING_ENABLED:
        _ACCESSED.add(path)
    if path not in SCHEMA:
        print(f"⚠️ [dna_schema] 路径不在 schema 中: {path}（返回 default={default}）", file=sys.stderr)
        return default
    value, exists = _resolve(data, path)
    return value if exists else default


# ── CLI ──

def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <raw.json> [--lax]", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    strict = "--lax" not in sys.argv

    with open(path) as f:
        data = json.load(f)

    errors, warnings = validate(data, strict=strict)

    basename = Path(path).name
    if errors:
        print(f"\n{'='*60}")
        print(f"  {basename}: {len(errors)} 错误, {len(warnings)} 警告")
        print(f"{'='*60}")
        for e in errors:
            print(f"  {e}")
        for w in warnings:
            print(f"  {w}")
        print(f"{'='*60}\n")
        sys.exit(1)
    else:
        print(f"✅ {basename}: schema 校验通过 ({len(SCHEMA)} paths, {len(warnings)} warnings)")
        for w in warnings:
            print(f"  {w}")
        sys.exit(0)


if __name__ == "__main__":
    main()
