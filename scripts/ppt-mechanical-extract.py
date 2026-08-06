
#!/usr/bin/env python3
"""
PPTX 全量机械提取模块——python-pptx 能做到但 ppt-dna-extract.py v3 没做的所有字段。
零 API 成本，纯代码。
"""

import json, sys, os
from collections import Counter, defaultdict
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.enum.chart import XL_CHART_TYPE
from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn


def rgb_to_hex(rgb):
    """RGBColor or int → #RRGGBB"""
    if rgb is None:
        return None
    if isinstance(rgb, RGBColor):
        return f"#{rgb.red:02X}{rgb.rgb[1]:02X}{rgb.rgb[2]:02X}" if hasattr(rgb, 'rgb') and rgb.rgb else str(rgb)
    if isinstance(rgb, int):
        return f"#{rgb:06X}"
    return str(rgb)


def extract_core_properties(prs):
    """CoreProperties: 作者/标题/时间"""
    cp = prs.core_properties
    return {
        "author": cp.author,
        "title": cp.title,
        "subject": cp.subject,
        "created": str(cp.created) if cp.created else None,
        "modified": str(cp.modified) if cp.modified else None,
        "last_modified_by": cp.last_modified_by,
        "category": cp.category,
    }


def extract_theme(prs):
    """主题色/字体定义（从 SlideMaster 或 SlideLayout 的关系中提取 theme1.xml）"""
    import lxml.etree as etree
    
    theme_xml = None
    
    # Method 1: Via slide master relationships
    for master in prs.slide_masters:
        for rel in master.part.rels.values():
            if 'theme' in str(rel.reltype).lower():
                theme_xml = rel.target_part.blob
                break
        if theme_xml:
            break
    
    # Method 2: Via slide layout
    if theme_xml is None and prs.slides:
        layout = prs.slides[0].slide_layout
        for rel in layout.part.rels.values():
            if 'theme' in str(rel.reltype).lower():
                theme_xml = rel.target_part.blob
                break
    
    if theme_xml is None:
        return {}
    
    root = etree.fromstring(theme_xml)
    NS = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
    
    # Color scheme
    clr = root.find('.//a:clrScheme', NS)
    colors = {}
    if clr is not None:
        colors['name'] = clr.get('name', '')
        for child in clr:
            tag = child.tag.split('}')[-1]
            srgb = child.find('a:srgbClr', NS)
            sys_clr = child.find('a:sysClr', NS)
            if srgb is not None:
                colors[tag] = '#' + srgb.get('val', '')
            elif sys_clr is not None:
                colors[tag] = sys_clr.get('lastClr', '')
    
    # Font scheme
    font_scheme = root.find('.//a:fontScheme', NS)
    fonts = {}
    if font_scheme is not None:
        for ftype in ['majorFont', 'minorFont']:
            f_el = font_scheme.find(f'a:{ftype}', NS)
            if f_el is not None:
                latin = f_el.find('a:latin', NS)
                ea = f_el.find('a:ea', NS)
                fonts[ftype.replace('Font', '')] = {
                    "latin": latin.get('typeface') if latin is not None else None,
                    "ea": ea.get('typeface') if ea is not None else None,
                }
    
    return {"colors": colors, "fonts": fonts}


def extract_transitions(prs):
    """每页切换动画类型/时长"""
    # Register p14 namespace
    from pptx.oxml.ns import _nsmap, NamespacePrefixedTag
    p14_uri = 'http://schemas.microsoft.com/office/powerpoint/2010/main'
    if 'p14' not in _nsmap:
        _nsmap['p14'] = p14_uri
    
    transitions = []
    for i, slide in enumerate(prs.slides):
        sld = slide.element
        trans = {}
        # Standard transition
        trans_el = sld.find('.//' + qn('p:transition'))
        if trans_el is not None:
            for child in trans_el:
                tag = child.tag.split('}')[-1]
                trans['type'] = tag
                dur = child.get('dur')
                if dur:
                    trans['duration_ms'] = int(dur) / 1000
                break
        # Morph transition
        if not trans:
            morph_el = sld.find('.//{' + p14_uri + '}morph')
            if morph_el is not None:
                trans['type'] = 'morph'
                dur = morph_el.get('dur')
                if dur:
                    trans['duration_ms'] = int(dur) / 1000

        transitions.append({
            "slide": i + 1,
            "has_transition": bool(trans),
            "transition": trans if trans else None,
        })
    return transitions


def extract_chart_details(shape):
    """
    图表细节——python-pptx Chart 对象的所有可读字段。
    返回 dict 或 None（如果不是图表）。
    """
    if not shape.has_chart:
        return None

    chart = shape.chart
    details = {
        "type": str(chart.chart_type) if chart.chart_type else None,
        "has_title": chart.has_title,
        "has_legend": chart.has_legend,
    }

    # Chart title text
    if chart.has_title:
        try:
            details["title_text"] = chart.chart_title.text_frame.text
        except:
            details["title_text"] = None

    # Legend position
    if chart.has_legend:
        try:
            details["legend_position"] = str(chart.legend.position) if chart.legend.position else None
        except:
            details["legend_position"] = None
        try:
            details["legend_include_in_layout"] = chart.legend.include_in_layout
        except:
            pass

    # Plots → series data counts
    plots_data = []
    for plot in chart.plots:
        plot_info = {"has_data_labels": plot.has_data_labels if hasattr(plot, 'has_data_labels') else None}
        series_list = []
        for series in plot.series:
            s = {"name": series.name if hasattr(series, 'name') else None}
            try:
                s["values_count"] = len(series.values)
            except:
                s["values_count"] = None
            series_list.append(s)
        plot_info["series"] = series_list
        plots_data.append(plot_info)
    details["plots"] = plots_data

    # Axes
    axes = {}
    for ax_name in ['category_axis', 'value_axis']:
        try:
            ax = getattr(chart, ax_name, None)
            if ax is None:
                continue
            ax_info = {
                "has_title": ax.has_title,
                "has_major_gridlines": ax.has_major_gridlines,
                "has_minor_gridlines": ax.has_minor_gridlines,
            }
            if ax.has_title:
                try:
                    ax_info["title_text"] = ax.axis_title.text_frame.text
                except:
                    pass
            axes[ax_name] = ax_info
        except:
            pass
    if axes:
        details["axes"] = axes

    return details


def extract_table_details(shape):
    """
    表格结构——python-pptx Table 对象。
    返回 dict 或 None。
    """
    if not shape.has_table:
        return None

    table = shape.table
    rows = len(table.rows)
    cols = len(table.columns)

    # Extract first 2 rows as sample (headers) + all headers
    headers = []
    for col_idx in range(cols):
        cell = table.cell(0, col_idx)
        headers.append(cell.text.strip())

    # Sample data (first data row)
    sample_row = []
    if rows > 1:
        for col_idx in range(cols):
            cell = table.cell(1, col_idx)
            sample_row.append(cell.text.strip())

    # Detect merged cells
    merged_count = 0
    for row_idx in range(rows):
        for col_idx in range(cols):
            cell = table.cell(row_idx, col_idx)
            if cell.is_merge_origin:
                merged_count += 1

    return {
        "rows": rows,
        "cols": cols,
        "headers": headers,
        "sample_row": sample_row,
        "merged_cells": merged_count,
        "total_cells": rows * cols,
    }


def extract_shape_style(shape):
    """Shape 非文本样式：填充/线型/阴影"""
    style = {"shape_type": str(shape.shape_type) if shape.shape_type else None}

    # Fill
    try:
        fill = shape.fill
        style["fill_type"] = str(fill.type) if fill.type is not None else None
        if hasattr(fill, 'fore_color') and fill.fore_color.type is not None:
            try:
                style["fill_color"] = rgb_to_hex(fill.fore_color.rgb)
            except:
                pass
    except:
        pass

    # Line
    try:
        line = shape.line
        if line.fill.type is not None:
            style["line_fill_type"] = str(line.fill.type)
            try:
                style["line_color"] = rgb_to_hex(line.color.rgb) if hasattr(line, 'color') and line.color.rgb else None
            except:
                pass
            style["line_width_pt"] = round(line.width / 12700, 1) if line.width else None
    except:
        pass

    # Shadow
    try:
        shadow = shape.shadow
        if not shadow.inherit:
            style["has_shadow"] = True
    except:
        pass

    return style


def extract_slide_mechanical(prs):
    """逐页全量机械提取"""
    slides_data = []

    for i, slide in enumerate(prs.slides):
        slide_info = {
            "slide_num": i + 1,
            "layout_name": slide.slide_layout.name if slide.slide_layout else None,
            "text_content": "",
            "shapes": [],
            "placeholders": [],
            "tables": [],
            "charts": [],
        }

        # Notes
        try:
            notes = slide.notes_slide
            slide_info["speaker_notes"] = notes.notes_text_frame.text.strip() if notes.notes_text_frame else None
        except:
            slide_info["speaker_notes"] = None

        # Shape traversal (handle groups recursively)
        def traverse_shapes(shapes, parent_group=None):
            for shape in shapes:
                shape_data = {
                    "name": shape.name,
                    "shape_type": str(shape.shape_type) if shape.shape_type else None,
                    "left_inches": round(shape.left / 914400, 2) if shape.left else None,
                    "top_inches": round(shape.top / 914400, 2) if shape.top else None,
                    "width_inches": round(shape.width / 914400, 2) if shape.width else None,
                    "height_inches": round(shape.height / 914400, 2) if shape.height else None,
                }

                # Style
                shape_data["style"] = extract_shape_style(shape)

                # Text content
                if shape.has_text_frame:
                    shape_data["text"] = shape.text_frame.text.strip()
                    slide_info["text_content"] += shape.text_frame.text + "\n"

                    # Font details (first run)
                    for para in shape.text_frame.paragraphs:
                        for run in para.runs:
                            font = run.font
                            shape_data["font"] = {
                                "name": font.name,
                                "size_pt": round(font.size / 12700, 1) if font.size else None,
                                "bold": font.bold,
                                "italic": font.italic,
                            }
                            try:
                                shape_data["font"]["color"] = rgb_to_hex(font.color.rgb) if font.color and font.color.rgb else None
                            except:
                                pass
                            break
                        break

                # Placeholder
                if shape.is_placeholder:
                    ph = shape.placeholder_format
                    shape_data["placeholder"] = {
                        "type": str(ph.type) if ph.type else None,
                        "idx": ph.idx,
                    }
                    slide_info["placeholders"].append(shape_data)

                # Image
                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    shape_data["image"] = {
                        "image_name": shape.name,
                        "alt_text": shape._element.get('descr', '') if hasattr(shape, '_element') else '',
                    }
                    # Try to get content_type (format)
                    try:
                        blip = shape._element.find('.//' + qn('a:blip'))
                        if blip is not None:
                            for emb in blip.attrib.values():
                                if emb.startswith('rId'):
                                    shape_data["image"]["has_embed"] = True
                                    break
                    except:
                        pass

                # Chart
                chart_details = extract_chart_details(shape)
                if chart_details:
                    slide_info["charts"].append(chart_details)

                # Table
                table_details = extract_table_details(shape)
                if table_details:
                    slide_info["tables"].append(table_details)

                # Hyperlink
                try:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            for run in para.runs:
                                if run.hyperlink.address:
                                    shape_data["hyperlink"] = run.hyperlink.address
                                    break
                except:
                    pass

                # Recurse into groups
                if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                    shape_data["group_children"] = []
                    traverse_shapes(shape.shapes, parent_group=shape_data["group_children"])

                slide_info["shapes"].append(shape_data)

        traverse_shapes(slide.shapes)
        slide_info["text_content"] = slide_info["text_content"].strip()
        slide_info["shape_count"] = len(slide_info["shapes"])
        slide_info["chart_count"] = len(slide_info["charts"])
        slide_info["table_count"] = len(slide_info["tables"])
        slide_info["placeholder_count"] = len(slide_info["placeholders"])

        slides_data.append(slide_info)

    return slides_data


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <file.pptx> [--output out.json]", file=sys.stderr)
        sys.exit(1)

    pptx_path = sys.argv[1]
    output = sys.argv[3] if len(sys.argv) > 3 and sys.argv[2] == '--output' else None

    prs = Presentation(pptx_path)

    result = {
        "source": os.path.basename(pptx_path),
        "core_properties": extract_core_properties(prs),
        "theme": extract_theme(prs),
        "transitions": extract_transitions(prs),
        "slides": extract_slide_mechanical(prs),
    }

    if output:
        with open(output, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"✅ 写入 {output} ({len(result['slides'])} slides)")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
