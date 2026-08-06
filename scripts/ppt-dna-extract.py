
#!/usr/bin/env python3
"""
PPT Design DNA Extractor — Three-Layer Pipeline
Usage: python ppt-dna-extract.py <input_file> [--output raw.json] [--resume]

Extracts L1 (visual surface) + L2 (narrative structure) + L3 (content DNA)
from .pptx or .pdf files. Supports resume from partial runs.

Input types:
  .pptx        → python-pptx mechanical + qwen-vl visual + LLM text
  .pdf (text)  → pymupdf mechanical + qwen-vl visual + LLM text
  .pdf (scanned)→ bailian-ocr + qwen-vl visual + LLM text
"""

import sys, json, os, base64, re, tempfile, subprocess, time
from pathlib import Path
from io import BytesIO
from collections import Counter

import fitz  # pymupdf
from openai import OpenAI
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

# ── Config ──
BAILIAN_KEY_PATH = os.path.expanduser("~/.hermes/.api_key")
BAILIAN_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
PPT_TO_MD = os.path.expanduser(
    "~/ppt-master/skills/ppt-master/scripts/source_to_md/ppt_to_md.py"
)
TMP_DIR = tempfile.mkdtemp(prefix="ppt-dna-extract-")

# ── Helpers ──
def progress(msg):
    print(f"[ppt-dna-extract] {msg}", file=sys.stderr, flush=True)

def load_bailian_client():
    k = open(BAILIAN_KEY_PATH).read().strip()
    return OpenAI(api_key=k, base_url=BAILIAN_BASE_URL)

def cost_tracker():
    """Accumulates API call costs."""
    return {"qwen_vl_calls": 0, "qwen_text_calls": 0, "ocr_pages": 0}

# ── 1. Input Type Detection ──
def detect_input_type(filepath):
    """
    Returns (input_type, page_count, text_extractable)
    input_type: 'pptx' | 'pdf-text' | 'pdf-scanned'
    """
    ext = Path(filepath).suffix.lower()
    if ext == '.pptx':
        prs = Presentation(filepath)
        return 'pptx', len(prs.slides), True
    elif ext == '.pdf':
        doc = fitz.open(filepath)
        page_count = len(doc)
        # Sample first 3 pages for text density
        text_chars = 0
        for i in range(min(3, page_count)):
            text_chars += len(doc[i].get_text())
        doc.close()
        avg_chars = text_chars / min(3, page_count)
        if avg_chars > 100:  # More than ~100 chars/page → text PDF
            return 'pdf-text', page_count, True
        else:
            return 'pdf-scanned', page_count, False
    else:
        raise ValueError(f"Unsupported file type: {ext}. Expected .pptx or .pdf")

# ── 2. Mechanical Extraction ──

def extract_pptx_mechanical(filepath):
    """python-pptx: colors, fonts, master, word count per page."""
    progress("机械提取 (.pptx)...")
    prs = Presentation(filepath)

    # --- Colors ---
    color_counter = Counter()
    total_fills = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    for run in para.runs:
                        try:
                            if run.font.color and run.font.color.rgb:
                                color_counter[str(run.font.color.rgb)] += 1
                                total_fills += 1
                        except:
                            pass
            try:
                if shape.fill and shape.fill.fore_color and shape.fill.fore_color.rgb:
                    color_counter[str(shape.fill.fore_color.rgb)] += 2  # fill counts more
                    total_fills += 2
            except:
                pass
            # Also scan line/border colors (often contain accent colors)
            try:
                if shape.line and shape.line.color and shape.line.color.rgb:
                    color_counter[str(shape.line.color.rgb)] += 3  # accent line counts most
                    total_fills += 3
            except:
                pass

    top_colors = color_counter.most_common(8)
    colors_out = {"hex_values": [], "usage_rules": {}}
    roles = ["primary", "secondary", "accent", "background", "text"]
    for i, (hex_val, count) in enumerate(top_colors):
        if i >= 5:
            break
        coverage = round(count / max(total_fills, 1), 2)
        colors_out["hex_values"].append({
            "role": roles[i] if i < len(roles) else f"color-{i+1}",
            "hex": f"#{hex_val}",
            "coverage": coverage,
            "confidence": "green"
        })
    colors_out["usage_rules"] = {
        "gradient_used": None,  # needs vision analysis
        "contrast_strategy": None,
        "notes": "hex extracted via python-pptx; usage rules require vision analysis"
    }
    colors_out["confidence"] = "green"

    # --- Fonts ---
    font_sizes = []
    font_names = []
    font_bolds = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    for run in para.runs:
                        if run.font.size:
                            font_sizes.append(run.font.size / 12700)  # EMU → pt
                        if run.font.name:
                            font_names.append(run.font.name)
                        if run.font.bold is not None:
                            font_bolds.append(run.font.bold)

    if font_sizes:
        sizes_sorted = sorted(font_sizes)
        # Identify title vs body by clustering
        large = [s for s in sizes_sorted if s >= 20]
        medium = [s for s in sizes_sorted if 12 <= s < 20]
        small = [s for s in sizes_sorted if s < 12]

        title_size = round(sum(large) / len(large), 1) if large else 24
        body_size = round(sum(medium) / len(medium), 1) if medium else 14
        caption_size = round(sum(small) / len(small), 1) if small else 10

        title_bold_ratio = sum(1 for s, b in zip(font_sizes, font_bolds) if s >= 20 and b) / max(len(large), 1)
    else:
        title_size = body_size = caption_size = None
        title_bold_ratio = 0

    font_name_counter = Counter(font_names)
    top_font = font_name_counter.most_common(1)[0][0] if font_name_counter else "unknown"

    fonts_out = {
        "title": {"name": top_font, "size": title_size, "weight": "bold" if title_bold_ratio > 0.5 else "regular"},
        "body": {"name": top_font, "size": body_size, "weight": "regular"},
        "caption": {"name": top_font, "size": caption_size, "weight": "regular"},
        "ratio_title_body": round(title_size / body_size, 2) if title_size and body_size else None,
        "confidence": "green" if font_sizes else "yellow"
    }

    # --- Master/Layout ---
    master_layouts = []
    for slide in prs.slides:
        layout_name = slide.slide_layout.name if slide.slide_layout else "unknown"
        master_layouts.append(layout_name)

    layout_counter = Counter(master_layouts)
    master_out = {
        "layouts_used": [l for l, _ in layout_counter.most_common()],
        "total_available": len(prs.slide_masters[0].slide_layouts) if prs.slide_masters else 0,
        "footer_consistency": None,
        "manual_edits_detected": None,
    }
    
    # ── P1.6 视觉层级检测 ──
    per_page_hierarchy = []
    for si, slide in enumerate(prs.slides):
        text_shapes = []
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                font_size = None
                font_bold = False
                alignment = None
                try:
                    for para in shape.text_frame.paragraphs:
                        for run in para.runs:
                            if run.font.size:
                                font_size = run.font.size / 12700
                                break
                        if font_size:
                            break
                    if shape.text_frame.paragraphs:
                        p = shape.text_frame.paragraphs[0]
                        if p.alignment:
                            alignment = str(p.alignment)
                except:
                    pass
                if font_size:
                    text_shapes.append({
                        "size_pt": round(font_size, 1),
                        "bold": font_bold,
                        "align": alignment,
                        "left": round(shape.left / 914400, 2) if shape.left else 0,  # EMU→inches
                        "top": round(shape.top / 914400, 2) if shape.top else 0,
                        "width": round(shape.width / 914400, 2) if shape.width else 0,
                    })
        
        # Classify into title/body/caption based on size clustering
        sizes = sorted([s["size_pt"] for s in text_shapes])
        if sizes:
            p33 = sizes[len(sizes)//3] if len(sizes)>=3 else sizes[0]
            p66 = sizes[2*len(sizes)//3] if len(sizes)>=3 else sizes[-1]
            titles = [s for s in text_shapes if s["size_pt"] >= p66]
            bodies = [s for s in text_shapes if p33 <= s["size_pt"] < p66]
            captions = [s for s in text_shapes if s["size_pt"] < p33]
        else:
            titles = bodies = captions = []
        
        avg_title = round(sum(s["size_pt"] for s in titles)/len(titles), 1) if titles else 0
        avg_body = round(sum(s["size_pt"] for s in bodies)/len(bodies), 1) if bodies else 0
        avg_caption = round(sum(s["size_pt"] for s in captions)/len(captions), 1) if captions else 0
        
        per_page_hierarchy.append({
            "page": si + 1,
            "title_size": avg_title,
            "body_size": avg_body,
            "caption_size": avg_caption,
            "ratio_title_body": round(avg_title / avg_body, 2) if avg_body else None,
            "ratio_body_caption": round(avg_body / avg_caption, 2) if avg_caption else None,
            "total_text_shapes": len(text_shapes),
        })
    
    # Aggregate
    all_ratios = [p["ratio_title_body"] for p in per_page_hierarchy if p["ratio_title_body"]]
    hierarchy_out = {
        "per_page": per_page_hierarchy,
        "avg_title_body_ratio": round(sum(all_ratios)/len(all_ratios), 2) if all_ratios else None,
        "hierarchy_type": "strong" if (sum(all_ratios)/len(all_ratios) if all_ratios else 1) > 2.0 else "subtle",
    }
    
    # ── P1.7 网格系统检测 ──
    # Collect all shape left/top/width/height in inches
    all_lefts = []
    all_tops = []
    all_widths = []
    all_heights = []
    slide_w = prs.slide_width / 914400  # EMU→inches
    slide_h = prs.slide_height / 914400
    
    for slide in prs.slides:
        for shape in slide.shapes:
            l = max(0, round(shape.left / 914400, 2)) if shape.left else 0
            t = max(0, round(shape.top / 914400, 2)) if shape.top else 0
            w = round(shape.width / 914400, 2) if shape.width else 0
            h = round(shape.height / 914400, 2) if shape.height else 0
            if w > 0.1 and h > 0.1:  # filter tiny elements
                all_lefts.append(l)
                all_tops.append(t)
                all_widths.append(w)
                all_heights.append(h)
    
    # Simple grid detection: cluster left/top values (clamp to slide bounds)
    def cluster(values, tolerance=0.5):
        if not values:
            return []
        sorted_vals = sorted(set(values))
        clusters = []
        current = [sorted_vals[0]]
        for v in sorted_vals[1:]:
            if v - current[-1] <= tolerance:
                current.append(v)
            else:
                clusters.append(round(sum(current)/len(current), 2))
                current = [v]
        clusters.append(round(sum(current)/len(current), 2))
        return sorted(clusters)
    
    cols = cluster(all_lefts)
    rows = cluster(all_tops)
    
    grid_out = {
        "slide_size": f"{slide_w:.1f}x{slide_h:.1f}in",
        "detected_columns": len(cols),
        "column_positions": cols,
        "detected_rows": len(rows),
        "row_positions": rows,
        "has_grid": len(cols) >= 2 and len(rows) >= 2,
        "total_shapes_analyzed": len(all_lefts),
    }
    
    # ── P1.9 留白率 ──
    # Use bounding box of all shapes per page (handles overlaps)
    from pptx.util import Emu
    total_area = slide_w * slide_h
    whitespace_by_page = []
    for si, slide in enumerate(prs.slides):
        content_area = 0
        # Collect all shape bounding boxes
        boxes = []
        for shape in slide.shapes:
            l = max(0, (shape.left / 914400)) if shape.left else 0
            t = max(0, (shape.top / 914400)) if shape.top else 0
            r = min(slide_w, l + (shape.width / 914400)) if shape.width else l
            b = min(slide_h, t + (shape.height / 914400)) if shape.height else t
            if r > l and b > t:
                boxes.append((l, t, r, b))
        
        # Simple: use union bounding box of all shapes
        if boxes:
            min_l = min(b[0] for b in boxes)
            min_t = min(b[1] for b in boxes)
            max_r = max(b[2] for b in boxes)
            max_b = max(b[3] for b in boxes)
            content_area = (max_r - min_l) * (max_b - min_t)
        
        ratio = round(1 - content_area / total_area, 3) if total_area > 0 else 1.0
        # Clamp to [0,1]
        ratio = max(0.0, min(1.0, ratio))
        whitespace_by_page.append({"page": si+1, "whitespace_ratio": ratio})
    
    avg_ws = round(sum(p["whitespace_ratio"] for p in whitespace_by_page) / len(whitespace_by_page), 3) if whitespace_by_page else 0
    whitespace_out = {
        "per_page": whitespace_by_page,
        "avg_whitespace": avg_ws,
        "breathing_room": "ample" if avg_ws > 0.7 else "moderate" if avg_ws > 0.5 else "dense",
    }

    # --- Word Count Per Page ---
    word_counts = []
    for slide in prs.slides:
        text = ""
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text += para.text
        # Count Chinese chars
        cn_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
        word_counts.append(cn_chars)

    return {
        "colors": colors_out,
        "fonts": fonts_out,
        "master": master_out,
        "hierarchy": hierarchy_out,
        "grid": grid_out,
        "whitespace": whitespace_out,
        "word_counts": word_counts,
        "page_count": len(prs.slides)
    }

def extract_pdf_mechanical(filepath):
    """pymupdf: fonts, word count per page."""
    progress("机械提取 (.pdf)...")
    doc = fitz.open(filepath)

    # --- Fonts ---
    font_names = []
    font_sizes_pt = []
    for page in doc:
        blocks = page.get_text("dict")["blocks"]
        for block in blocks:
            if "lines" in block:
                for line in block["lines"]:
                    for span in line["spans"]:
                        font_names.append(span["font"])
                        font_sizes_pt.append(span["size"])

    font_name_counter = Counter(font_names)
    top_font_name = font_name_counter.most_common(1)[0][0] if font_name_counter else "unknown"

    if font_sizes_pt:
        sizes_sorted = sorted(font_sizes_pt)
        large = [s for s in sizes_sorted if s >= 18]
        medium = [s for s in sizes_sorted if 11 <= s < 18]
        small = [s for s in sizes_sorted if s < 11]
        title_size = round(sum(large) / len(large), 1) if large else None
        body_size = round(sum(medium) / len(medium), 1) if medium else None
        caption_size = round(sum(small) / len(small), 1) if small else None
    else:
        title_size = body_size = caption_size = None

    fonts_out = {
        "title": {"name": top_font_name, "size": title_size, "weight": "unknown"},
        "body": {"name": top_font_name, "size": body_size, "weight": "unknown"},
        "caption": {"name": top_font_name, "size": caption_size, "weight": "unknown"},
        "ratio_title_body": round(title_size / body_size, 2) if title_size and body_size else None,
        "confidence": "yellow"  # PDF has less font info than pptx
    }

    # --- Colors: not extractable from PDF mechanically ---
    colors_out = {
        "hex_values": [],
        "usage_rules": {},
        "confidence": "white"  # requires vision analysis
    }

    # --- Word counts ---
    word_counts = []
    for page in doc:
        text = page.get_text()
        cn_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
        word_counts.append(cn_chars)

    doc.close()
    return {
        "colors": colors_out,
        "fonts": fonts_out,
        "master": {
            "layouts_used": [],
            "total_available": 0,
            "footer_consistency": None,
            "manual_edits_detected": None,
            "confidence": "white"
        },
        "word_counts": word_counts,
        "page_count": len(word_counts)
    }

def extract_pdf_scanned_ocr(filepath, bailian_client):
    """bailian-ocr: extract text from scanned pages."""
    progress("扫描型 PDF — OCR 提取文本...")
    doc = fitz.open(filepath)
    page_count = len(doc)
    all_text = []

    for i in range(page_count):
        progress(f"  OCR [{i+1}/{page_count}]")
        page = doc[i]
        # Render page to image
        pix = page.get_pixmap(dpi=200)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

        # Resize to max 2000px
        if max(img.width, img.height) > 2000:
            img.thumbnail((2000, 2000), Image.LANCZOS)

        buf = BytesIO()
        img.save(buf, 'JPEG', quality=80)
        img_b64 = base64.b64encode(buf.getvalue()).decode()

        response = bailian_client.chat.completions.create(
            model="qwen3-vl-flash",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
                    {"type": "text", "text": "请完整识别图片中的所有文字。直接输出文字内容，不要添加解释。"}
                ]
            }],
            max_tokens=2000,
        )
        all_text.append(response.choices[0].message.content)

    doc.close()

    # Return combined text and word counts
    word_counts = [len(re.findall(r'[\u4e00-\u9fff]', t)) for t in all_text]
    progress(f"  OCR 完成，总中文字符: {sum(word_counts)}")
    return all_text, word_counts

# ── 3. Page-to-Image Conversion ──
def convert_to_images(filepath, input_type, page_count):
    """Convert document pages to JPEG images for vision analysis."""
    progress(f"转换 {page_count} 页为图片...")
    image_dir = os.path.join(TMP_DIR, "pages")
    os.makedirs(image_dir, exist_ok=True)
    hidden_slides = set()  # populated for pptx, empty for pdf

    if input_type == 'pptx':
        # Two-step: python-pptx normalization → LibreOffice PDF
        # Many real-world PPTX files have XML quirks that LibreOffice rejects.
        # python-pptx reads them fine; saving normalizes the XML.
        temp_pptx = os.path.join(TMP_DIR, "input.pptx")
        pdf_path = os.path.join(TMP_DIR, "input.pdf")
        progress("  python-pptx 规范化 XML...")
        try:
            prs = Presentation(filepath)
            prs.save(temp_pptx)
            progress(f"  ✓ 规范化完成 ({len(prs.slides)} slides)")
        except Exception as e:
            progress(f"  ⚠ python-pptx 规范化失败: {e}，跳过视觉分析")
            return [None] * page_count, {}
        
        # Detect hidden slides BEFORE conversion
        import zipfile, xml.etree.ElementTree as ET, shutil
        hidden_slides = set()  # 1-indexed slide numbers
        with zipfile.ZipFile(temp_pptx, 'r') as z:
            slide_files = sorted([n for n in z.namelist() if 'slides/slide' in n and n.endswith('.xml')])
            for i, sf in enumerate(slide_files):
                xml_data = z.read(sf)
                root = ET.fromstring(xml_data)
                if root.get('show', '1') == '0':
                    hidden_slides.add(i + 1)
        
        if hidden_slides:
            progress(f"  ⚠ 检测到 {len(hidden_slides)} 张隐藏幻灯片: {sorted(hidden_slides)}")
            progress(f"     临时移除 show=0 以渲染所有幻灯片...")
            # Modify the PPTX: remove show=0 from hidden slides
            with zipfile.ZipFile(temp_pptx, 'r') as zin:
                with zipfile.ZipFile(temp_pptx + '.unhidden', 'w', zipfile.ZIP_DEFLATED) as zout:
                    for item in zin.infolist():
                        data = zin.read(item.filename)
                        if item.filename in [slide_files[i] for i in range(len(slide_files)) if (i+1) in hidden_slides]:
                            root = ET.fromstring(data)
                            if 'show' in root.attrib:
                                del root.attrib['show']
                            data = ET.tostring(root, encoding='UTF-8', xml_declaration=True)
                        zout.writestr(item, data)
            shutil.move(temp_pptx + '.unhidden', temp_pptx)
        
        progress("  LibreOffice .pptx → .pdf...")
        try:
            subprocess.run([
                "libreoffice", "--headless", "--convert-to", "pdf",
                "--outdir", TMP_DIR, temp_pptx
            ], check=True, capture_output=True, timeout=120)
        except subprocess.CalledProcessError as e:
            progress(f"  ⚠ LibreOffice 转换失败: {e.stderr.decode() if e.stderr else str(e)}")
            progress(f"     L1配色/字体/母版已从python-pptx提取，L2/L3文本分析照常进行")
            return [None] * page_count, {}
        # LibreOffice names output as input.pdf in outdir when input is simple name
    else:
        pdf_path = filepath

    # Verify PDF exists and is non-empty
    if not os.path.exists(pdf_path) or os.path.getsize(pdf_path) < 1024:
        progress(f"  ⚠ PDF 无效（{os.path.getsize(pdf_path) if os.path.exists(pdf_path) else 0} bytes），跳过视觉分析")
        return [None] * page_count, {}

    # pdftoppm → JPEG (use actual PDF page count, not PPTX slide count)
    # Get real page count from PDF
    import subprocess as sp
    pdf_info = sp.run(["pdfinfo", pdf_path], capture_output=True, text=True)
    pdf_page_count = page_count  # default
    for line in pdf_info.stdout.split('\n'):
        if line.startswith("Pages:"):
            try:
                pdf_page_count = int(line.split(":")[1].strip())
            except:
                pass
    
    if pdf_page_count < page_count:
        lost = page_count - pdf_page_count
        progress(f"  ⚠ PDF 仅含 {pdf_page_count} 页（PPTX 有 {page_count} slides）—— {lost} 页在转换中丢失！")
        progress(f"     可能原因：非隐藏幻灯片因兼容性问题丢失，非隐藏问题")
    
    # Generate images for actual PDF pages only
    image_paths = [None] * page_count  # Full-sized list, extra slots stay None
    for i in range(1, pdf_page_count + 1):
        out_prefix = os.path.join(image_dir, f"page-{i:03d}")
        try:
            subprocess.run([
                "pdftoppm", "-jpeg", "-r", "150",
                "-f", str(i), "-l", str(i),
                pdf_path, out_prefix
            ], check=True, capture_output=True)
        except subprocess.CalledProcessError:
            progress(f"  ⚠ 页 {i} pdftoppm 失败，跳过此页视觉分析")
            continue  # Don't kill all — skip this page only
        
        # Find generated image for this page
        import glob as _glob
        matches = _glob.glob(os.path.join(image_dir, f"page-{i:03d}*.jpg"))
        if matches:
            image_paths[i-1] = matches[0]
        else:
            progress(f"  ⚠ 页 {i} 图片生成失败（找不到匹配文件）")

    metadata = {"hidden_slides": sorted(hidden_slides) if hidden_slides else []}
    return image_paths, metadata

# ── 4. Vision Analysis ──
VISION_PROMPT = """分析这张 PPT 页面的视觉设计。输出 JSON（只输出 JSON，不要其他文字）：

{
  "page_role": "cover|toc|section_divider|argument|evidence|case_study|closing",
  "layout": {
    "style": "swiss-minimal|editorial|soft-rounded|dark-tech|brutalist|blueprint|memphis|zine|photo-editorial|data-journalism|ink-wash|glassmorphism|corporate|minimal|academic|creative",
    "composition": "centered|left-title|right-title|two-column|full-bleed|grid|asymmetric",
    "text_image_ratio": "text-heavy|balanced|image-heavy"
  },
  "chart": {
    "present": true/false,
    "type": "bar|line|pie|radar|area|scatter|table|bullet|none",
    "data_labels": "full|key-only|none",
    "legend_position": "top|bottom|left|right|none",
    "has_title": true/false,
    "has_source_citation": true/false,
    "standalone": true/false,
    "grid_visible": true/false,
    "line_style": "thin|medium|thick|none"
  },
  "image": {
    "present": true/false,
    "type": "photo|illustration|abstract|geometric|3d|organic|none",
    "narrative_role": "atmosphere|argument|evidence|decorative",
    "position": "full-bleed|left|right|top|bottom|center|background"
  },
  "decoration": {
    "dividers": true/false,
    "icons": true/false,
    "geometric_shapes": true/false,
    "callout_boxes": true/false,
    "nature": "structural|atmospheric|none"
  },
  "gradient_used": true/false,
  "contrast_strategy": "high|moderate|low",
  "colors_observed": ["描述观察到的颜色，如 '深蓝背景' '白色文字' '金色强调线'"],
  "confidence": "green|yellow|red"
}"""

def vision_analyze_page(client, image_path, page_num, total):
    """qwen-vl-max: analyze single page."""
    img = Image.open(image_path)
    if max(img.width, img.height) > 1200:
        img.thumbnail((1200, 1200), Image.LANCZOS)
    buf = BytesIO()
    img.save(buf, 'JPEG', quality=75)
    img_b64 = base64.b64encode(buf.getvalue()).decode()

    response = client.chat.completions.create(
        model="qwen3-vl-flash",
        messages=[{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
                {"type": "text", "text": VISION_PROMPT}
            ]
        }],
        max_tokens=800,
    )
    raw = response.choices[0].message.content

    # Try to extract JSON from response
    try:
        # Find JSON block
        json_match = re.search(r'\{[\s\S]*\}', raw)
        if json_match:
            return json.loads(json_match.group())
    except json.JSONDecodeError:
        pass

    # Fallback: return raw text
    return {"raw": raw, "parse_error": True}

def vision_analyze_all(input_path, input_type, page_count, raw_data, resume=False):
    """Per-page visual analysis with progress + resume."""
    progress(f"视觉分析 ({page_count} 页)...")

    client = load_bailian_client()
    costs = raw_data.get("_costs", cost_tracker())

    image_paths, conv_metadata = convert_to_images(input_path, input_type, page_count)

    # Check if image conversion failed entirely
    if all(p is None for p in image_paths):
        progress("  视觉分析跳过（图片转换失败），L2/L3 文本分析照常")
        return

    # Resume check
    completed = raw_data.get("vision_progress", {}).get("completed", [])
    if resume and completed:
        progress(f"  续传模式：跳过已完成 {len(completed)} 页")

    if "vision" not in raw_data:
        raw_data["vision"] = {}

    for i in range(page_count):
        page_num = i + 1

        if page_num in completed:
            continue

        if image_paths[i] is None:
            raw_data["vision"][str(page_num)] = {"error": "image generation failed"}
            continue

        try:
            result = vision_analyze_page(client, image_paths[i], page_num, page_count)
            raw_data["vision"][str(page_num)] = result
            costs["qwen_vl_calls"] += 1

            # Progress callback every 5 pages
            if page_num % 5 == 0 or page_num == page_count:
                progress(f"  [{page_num}/{page_count}] 视觉分析完成")

            # Save progress for resume
            completed.append(page_num)
            raw_data["vision_progress"] = {"total": page_count, "completed": completed}

            # Write intermediate save
            with open(raw_data.get("_output_path", "/tmp/ppt-dna-raw-tmp.json"), 'w') as f:
                json.dump(raw_data, f, ensure_ascii=False, indent=2)

        except Exception as e:
            progress(f"  ⚠ 页 {page_num} 视觉分析失败: {e}")
            raw_data["vision"][str(page_num)] = {"error": str(e)}

    raw_data["_costs"] = costs
    # Clear progress on completion
    raw_data.pop("vision_progress", None)

    progress(f"  视觉分析完成，{costs['qwen_vl_calls']} 次 API 调用")

# ── 5. LLM Text Analysis (L2 + L3) ──
L2_L3_PROMPT_TEMPLATE = """分析以下 PPT 的叙事结构和内容 DNA。输出 JSON（只输出 JSON）：

## PPT 文本内容
{text_sections}

## 要求
分析以下维度，基于文本内容推断（不是视觉分析——这已在另一个步骤完成）：

### L2 叙事架构
1. narrative_mode: "pyramid"|"showcase"|"narrative"|"instructional"|"briefing"
   - pyramid: 封面即核心论点，后续逐层展开
   - showcase: 层层铺垫，最后揭示答案
   - narrative: 按时间/流程/故事线推进
   - instructional: 概念→示例→练习→总结
   - briefing: 事实陈述→数据支撑→总结

2. scqa_used: true/false — 是否有「情境-冲突-问题-答案」结构
3. scqa_position: "opening"|"per_chapter"|"implicit"|"none"
4. scqa_intensity: "mild"|"moderate"|"sharp"

5. title_style: {{"judgment": 0.XX, "topic": 0.XX, "question": 0.XX}}
   - 判断句=标题就是独立论点，不看正文也知道这页要说什么。示例：
     * 数字型：「Q3营收增长23%，核心产品线贡献80%增量」
     * 策略型：「政策解读：被动解读转为主动沟通，积极协同连锁找寻应对措施」
     * 行动型：「追根溯源：与门店店员共同寻找合规获取处方渠道，建立台账」
     * 结论型：「创新合作：与DOD深度拉手，依托医院处方流转实现体重科学管理」
     **规则：中文PPT中「XX：具体做法/结论」格式=判断句，不是主题句。**
   - 主题句=标题只是话题标签，不看正文不知道具体内容。示例：
     * 「Q3营收分析」「产品管线进展」「市场情况」
     **规则：只有话题没有结论/做法/数字=主题句。**
   - 提问句=标题是问题

6. argument_rhythm: "fast"|"slow"|"evidence-driven"
   - fast: 论述页和证据页频繁交替
   - slow: 论述为主，偶尔插证据
   - evidence-driven: 证据先行，结论在后

7. max_consecutive_argument: 最长连续论证页数
8. max_consecutive_evidence: 最长连续证据页数

9. chapter_density: {{"type": "focused"|"broad"|"uneven", "chapters": [{{"title": "章名", "pages": N}}]}}
   根据文本内容推断章节划分

10. page_role_sequence: [{{"page": 1, "role": "cover"|"toc"|"section_divider"|"argument"|"evidence"|"closing", "summary": "一句话内容"}}]
    给每一页分配角色

### L3 内容 DNA
11. data_framework: {{"raw_numbers": 0.XX, "percentages": 0.XX, "comparisons": 0.XX, "trends": 0.XX, "attribution": 0.XX, "forecast": 0.XX}}
    根据文本中数据呈现方式的比例

12. audience_hypothesis: {{"target": "executives"|"internal_team"|"general"|"investors"|"academic", "term_level": "high"|"moderate"|"low", "background_setup": "extensive"|"moderate"|"minimal", "persuasion_strategy": "data-driven"|"story-driven"|"authority-driven", "has_cta": true/false, "confidence": "green"|"yellow"|"red"}}

13. density_by_role: {{"cover": N, "argument": N, "evidence": N, "section_divider": N, "closing": N}}
    每种页面角色的中位字数（中文字符数）

14. image_argument_roles: {{"atmosphere": N, "argument": N, "evidence": N, "decorative": N}}
    按论证角色分类的图片数量（从文本推断——如果文本提到图表/数据/截图=argument/evidence；如果文本描述氛围/背景=atmosphere）

15. cover_strategy: 一句话——封面页的叙事策略（如「个人权威+数据锚定」「一句话核心主张」「悬念式提问」）

16. closing_strategy: 一句话——结尾页的叙事策略（如「总结+CTA」「情感升华」「金句收尾」）

17. argument_rhythm_freq: 论述页和证据页的平均切换频率（总切换次数/总页数）

### L2 新增：金字塔深度 + 情感曲线
18. argument_hierarchy: {{"max_depth": N, "structure": "flat"|"deep"|"mixed", "description": "一句话"}}
    - max_depth: 论证结构的最大嵌套层数（论点→论据→证据=深度3）
    - structure: flat=单层论述、deep=多层嵌套、mixed=深浅交替
    - 示例：封面论点→第一章3级论据→第二章直接证据→结构为mixed，深度4

19. emotional_tone_sequence: [{{"page": 1, "tone": "positive"|"negative"|"neutral"|"turning_point"|"climax"|"resolution", "summary": "一句话说明情感变化"}}]
    - 给每一页标注情感基调（Duarte Sparkline 方法）
    - positive: 展示成果/乐观展望/成功案例
    - negative: 指出问题/风险/差距/危机
    - neutral: 事实陈述/数据罗列/客观信息
    - turning_point: 从问题转向解决方案的转折页
    - climax: 情感高潮/核心主张最强音
    - resolution: 收尾/总结/展望

### L3 新增：MECE 检查
20. mece_assessment: {{"is_mece": true/false, "gaps": ["缺失的维度"], "overlaps": ["重复覆盖的区域"], "confidence": "green"|"yellow"|"red"}}
    - 判断PPT内容覆盖是否「互斥且穷尽」（MECE原则）
    - gaps: 受众期望看到但PPT没覆盖的维度
    - overlaps: 多个章节重复讨论的同一话题
    - 基于章节标题和内容主题推断

## 上下文
总页数: {page_count}
每页字数: {word_counts}

输出纯 JSON（不要 markdown 代码块），必须包含以下所有键：
L2: narrative_mode, scqa_used, scqa_position, scqa_intensity, title_style, argument_rhythm, max_consecutive_argument, max_consecutive_evidence, chapter_density, page_role_sequence, cover_strategy, closing_strategy, argument_rhythm_freq, argument_hierarchy, emotional_tone_sequence
L3: data_framework, audience_hypothesis, density_by_role, image_argument_roles, mece_assessment
共 20 个顶层键，缺一不可。"""

def analyze_l2_l3(client, extracted_texts, word_counts, page_count):
    """LLM analysis: L2 narrative structure + L3 content DNA."""
    progress("文本分析 (L2 叙事 + L3 内容DNA)...")

    # Build text sections
    sections = []
    for i, text in enumerate(extracted_texts):
        if text and text.strip():
            sections.append(f"## 第{i+1}页\n{text[:500]}")  # Truncate per page
    text_block = "\n\n".join(sections)

    prompt = L2_L3_PROMPT_TEMPLATE.format(
        text_sections=text_block,
        page_count=page_count,
        word_counts=json.dumps(word_counts)
    )

    # Use qwen3.7-max for structured analysis
    response = client.chat.completions.create(
        model="qwen-plus",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=3000,
        temperature=0.1,
    )
    raw = response.choices[0].message.content
    progress(f"  LLM 返回长度: {len(raw)} 字符")

    # Extract JSON
    try:
        json_match = re.search(r'\{[\s\S]*\}', raw)
        if json_match:
            result = json.loads(json_match.group())
            progress(f"  JSON 解析成功: {len(result)} 个键")
            return result
    except json.JSONDecodeError as e:
        progress(f"  JSON 解析失败: {e}")

    return {"raw": raw, "parse_error": True}

# ── 6. Main ──
def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.pptx|input.pdf> [--output raw.json] [--resume]", file=sys.stderr)
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = None
    resume = False

    for i, arg in enumerate(sys.argv):
        if arg == '--output' and i + 1 < len(sys.argv):
            output_path = sys.argv[i + 1]
        elif arg == '--resume':
            resume = True

    if output_path is None:
        base = Path(input_path).stem
        output_path = f"/tmp/{base}-dna-raw.json"

    progress(f"输入: {input_path}")
    progress(f"输出: {output_path}")

    # Step 1: Detect input type
    input_type, page_count, text_extractable = detect_input_type(input_path)
    progress(f"类型: {input_type} | 页数: {page_count} | 文本可提取: {text_extractable}")

    # Step 2: Mechanical extraction
    if input_type == 'pptx':
        mech = extract_pptx_mechanical(input_path)
        word_counts = mech.pop("word_counts")
        page_count_actual = mech.pop("page_count")

        # Extract text via ppt_to_md
        progress("文本提取 (ppt_to_md)...")
        text_path = os.path.join(TMP_DIR, "extracted.md")
        subprocess.run([
            sys.executable, PPT_TO_MD, input_path, "-o", text_path
        ], check=True, capture_output=True, timeout=60)

        with open(text_path) as f:
            md_text = f.read()

        # Split by page markers
        pages = re.split(r'\n(?=## |# )', md_text)
        extracted_texts = [p for p in pages if p.strip()]

    elif input_type == 'pdf-text':
        mech = extract_pdf_mechanical(input_path)
        word_counts = mech.pop("word_counts")
        page_count_actual = mech.pop("page_count")

        # Extract text via pymupdf
        doc = fitz.open(input_path)
        extracted_texts = [doc[i].get_text() for i in range(page_count_actual)]
        doc.close()

    else:  # pdf-scanned
        progress("扫描型 PDF — 跳过机械提取")
        mech = {
            "colors": {"hex_values": [], "usage_rules": {}, "confidence": "white"},
            "fonts": {"title": {}, "body": {}, "caption": {}, "confidence": "white"},
            "master": {"layouts_used": [], "confidence": "white"},
        }
        client = load_bailian_client()
        extracted_texts, word_counts = extract_pdf_scanned_ocr(input_path, client)
        page_count_actual = len(word_counts)
        mech["_costs"] = {"qwen_vl_calls": 0, "qwen_text_calls": 0, "ocr_pages": page_count_actual}

    # Build raw_data
    costs = mech.pop("_costs", cost_tracker())

    # Resume: load existing raw.json to recover vision_progress
    vision_progress = {}
    if resume and os.path.exists(output_path):
        progress("续传模式：加载已有 raw.json...")
        try:
            with open(output_path) as f:
                old_data = json.load(f)
            vision_progress = old_data.get("vision_progress", {})
            if vision_progress:
                progress(f"  恢复进度：已完成 {len(vision_progress.get('completed', []))} 页")
        except Exception as e:
            progress(f"  ⚠ 加载失败: {e}")

    raw_data = {
        "source": {
            "file": os.path.basename(input_path),
            "full_path": input_path,
            "pages": page_count_actual,
            "input_type": input_type
        },
        "l1_surface": mech,
        "l2_structure": {},
        "l3_semantics": {},
        "_costs": costs,
        "_output_path": output_path,
    }

    # Inject vision_progress if resuming
    if vision_progress:
        raw_data["vision_progress"] = vision_progress

    # Step 3: Visual analysis (all types — scanned PDFs also need layout/chart/deco analysis)
    vision_analyze_all(input_path, input_type, page_count_actual, raw_data, resume)

    # Step 3.5: Aggregate vision data into l1_surface for mapping engine
    progress("聚合视觉数据到 L1...")
    vision_data = raw_data.get("vision", {})
    if vision_data:
        # Aggregate charts
        chart_types = []
        chart_labels = []
        chart_legends = []
        chart_titles = 0
        chart_sources = 0
        chart_standalone = 0
        chart_grid_count = 0
        chart_line_styles = []
        for pn in sorted(vision_data.keys(), key=int):
            v = vision_data[pn]
            chart = v.get("chart", {})
            if chart.get("present") and chart.get("type") not in (None, "none", ""):
                chart_types.append(chart["type"])
                chart_labels.append(chart.get("data_labels", "none"))
                chart_legends.append(chart.get("legend_position", "none"))
                if chart.get("has_title"):
                    chart_titles += 1
                if chart.get("has_source_citation"):
                    chart_sources += 1
                if chart.get("standalone"):
                    chart_standalone += 1
                if chart.get("grid_visible"):
                    chart_grid_count += 1
                ls = chart.get("line_style")
                if ls and ls != "none":
                    chart_line_styles.append(ls)

        all_chart_types = ["bar", "line", "pie", "radar", "area", "scatter", "table", "bullet"]
        chart_counter = Counter(chart_types)
        total_charts = len(chart_types) or 1
        chart_usage = {t: round(chart_counter.get(t, 0) / total_charts, 2) for t in all_chart_types}
        never_use = [t for t in all_chart_types if chart_counter.get(t, 0) == 0]

        raw_data["l1_surface"]["charts"] = {
            "usage": chart_usage,
            "never_use": never_use,
            "data_labels": Counter(chart_labels).most_common(1)[0][0] if chart_labels else "none",
            "legend_position": Counter(chart_legends).most_common(1)[0][0] if chart_legends else "none",
            "has_title": chart_titles,
            "has_source_citation": chart_sources,
            "standalone": chart_standalone,
            "grid_visible": chart_grid_count,
            "line_style": Counter(chart_line_styles).most_common(1)[0][0] if chart_line_styles else "none",
            "total_charts": total_charts,
            "confidence": "green" if chart_types else "yellow"
        }

        # Aggregate images
        image_types = []
        image_roles = {"atmosphere": 0, "argument": 0, "evidence": 0, "decorative": 0}
        image_positions = []
        for pn in sorted(vision_data.keys(), key=int):
            v = vision_data[pn]
            img = v.get("image", {})
            if img.get("present"):
                image_types.append(img.get("type", "unknown"))
                role = img.get("narrative_role", "decorative")
                if role in image_roles:
                    image_roles[role] += 1
                image_positions.append(img.get("position", "unknown"))

        raw_data["l1_surface"]["images"] = {
            "types": list(set(image_types)) if image_types else [],
            "narrative_role": {k: v for k, v in image_roles.items()},
            "positions": Counter(image_positions).most_common(3) if image_positions else [],
            "total": len(image_types),
            "confidence": "green" if image_types else "yellow"
        }

        # Aggregate decoration
        deco_natures = []
        has_dividers = 0
        has_icons = 0
        has_geometric_shapes = 0
        has_callout_boxes = 0
        for pn in sorted(vision_data.keys(), key=int):
            v = vision_data[pn]
            deco = v.get("decoration", {})
            if deco.get("dividers"):
                has_dividers += 1
            if deco.get("icons"):
                has_icons += 1
            if deco.get("geometric_shapes"):
                has_geometric_shapes += 1
            if deco.get("callout_boxes"):
                has_callout_boxes += 1
            nature = deco.get("nature", "none")
            if nature != "none":
                deco_natures.append(nature)

        total_pages = len(vision_data) or 1
        raw_data["l1_surface"]["decoration"] = {
            "dividers_pct": round(has_dividers / total_pages, 2),
            "icons_pct": round(has_icons / total_pages, 2),
            "geometric_shapes_pct": round(has_geometric_shapes / total_pages, 2),
            "callout_boxes_pct": round(has_callout_boxes / total_pages, 2),
            "natures": list(set(deco_natures)),
            "moderation": "sparse" if (has_dividers + has_icons) / total_pages < 1 else "moderate",
            "confidence": "green" if deco_natures else "yellow"
        }

        # Aggregate layouts (was MISSING before 2026-06-23 - the per-page layout data existed but never aggregated)
        layout_styles = []
        layout_compositions = []
        layout_text_img_ratios = []
        page_roles = []
        for pn in sorted(vision_data.keys(), key=int):
            v = vision_data[pn]
            layout = v.get("layout", {})
            style = layout.get("style")
            comp = layout.get("composition")
            ratio = layout.get("text_image_ratio")
            role = v.get("page_role")
            if style:
                layout_styles.append(style)
            if comp:
                layout_compositions.append(comp)
            if ratio:
                layout_text_img_ratios.append(ratio)
            if role:
                page_roles.append(role)
        
        raw_data["l1_surface"]["layouts"] = {
            "dominant_style": Counter(layout_styles).most_common(1)[0][0] if layout_styles else None,
            "style_distribution": dict(Counter(layout_styles).most_common()),
            "dominant_composition": Counter(layout_compositions).most_common(1)[0][0] if layout_compositions else None,
            "composition_distribution": dict(Counter(layout_compositions).most_common()),
            "text_image_ratio": dict(Counter(layout_text_img_ratios).most_common()),
            "cover_style": layout_styles[0] if layout_styles else None,
            "page_role_distribution": dict(Counter(page_roles).most_common()),
            "total_analyzed": len(vision_data),
            "confidence": "green" if layout_styles else "yellow"
        }

        # Aggregate gradient/contrast
        gradient_used = 0
        contrast_strategies = []
        for pn in sorted(vision_data.keys(), key=int):
            v = vision_data[pn]
            if v.get("gradient_used"):
                gradient_used += 1
            cs = v.get("contrast_strategy")
            if cs:
                contrast_strategies.append(cs)
        
        raw_data["l1_surface"]["gradient"] = {
            "gradient_used": gradient_used > 0,
            "gradient_pages": gradient_used,
            "contrast_strategy": Counter(contrast_strategies).most_common(1)[0][0] if contrast_strategies else None,
            "confidence": "green",
        }

        # Aggregate colors observed
        all_colors = []
        for pn in sorted(vision_data.keys(), key=int):
            v = vision_data[pn]
            colors = v.get("colors_observed", [])
            if isinstance(colors, list):
                all_colors.extend(colors)
        raw_data["l1_surface"]["colors"]["observed_names"] = list(set(all_colors))[:10]
        progress(f"  聚合完成：{len(chart_types)} 图表 + {len(image_types)} 图片 + {len(all_colors)} 色名")

    # Step 4: LLM text analysis (L2 + L3)
    client = load_bailian_client()
    l2_l3 = analyze_l2_l3(client, extracted_texts, word_counts, page_count_actual)
    costs["qwen_text_calls"] += 1
    progress(f"  analyze_l2_l3 返回 {len(l2_l3)} 个键: {list(l2_l3.keys())[:10]}")

    # Handle nested {"L2": {...}, "L3": {...}} structure + alternative key names
    l2_result = {}
    l3_result = {}
    
    # Try standard keys first
    if "L2" in l2_l3 and isinstance(l2_l3["L2"], dict):
        l2_result = l2_l3["L2"]
        l3_result = l2_l3.get("L3", {})
    # Try LLM's natural key names (L2_narrative_architecture, L3_content_DNA, etc.)
    else:
        for k in l2_l3:
            kl = k.lower()
            if isinstance(l2_l3[k], dict):
                if 'l2' in kl or 'narrative' in kl or 'structure' in kl:
                    l2_result = l2_l3[k]
                elif 'l3' in kl or 'content' in kl or 'semantic' in kl or 'dna' in kl:
                    l3_result = l2_l3[k]
        # Fallback: if no L2/L3 keys found, treat the whole dict as flat
        if not l2_result and not l3_result:
            l2_result = l3_result = l2_l3

    # Split result
    l2_keys = ["narrative_mode", "scqa_used", "scqa_position", "scqa_intensity",
                "title_style", "argument_rhythm", "max_consecutive_argument",
                "max_consecutive_evidence", "chapter_density", "page_role_sequence",
                "cover_strategy", "closing_strategy", "argument_rhythm_freq",
                "argument_hierarchy", "emotional_tone_sequence"]
    l3_keys = ["data_framework", "audience_hypothesis", "density_by_role",
                "image_argument_roles", "mece_assessment"]

    raw_data["l2_structure"] = {k: l2_result.get(k) for k in l2_keys if k in l2_result}
    raw_data["l3_semantics"] = {k: l3_result.get(k) for k in l3_keys if k in l3_result}
    progress(f"  L2 提取到 {len(raw_data['l2_structure'])} 个键, L3 提取到 {len(raw_data['l3_semantics'])} 个键")

    # If LLM returned parse_error, keep raw
    if "parse_error" in l2_l3:
        raw_data["l2_structure"]["_raw"] = l2_l3.get("raw", "")
        raw_data["l3_semantics"]["_raw"] = l2_l3.get("raw", "")

    raw_data["_costs"] = costs

    # Step 5: Write output
    with open(output_path, 'w') as f:
        json.dump(raw_data, f, ensure_ascii=False, indent=2)

    # Report
    est_cost = costs["qwen_vl_calls"] * 0.005 + costs["qwen_text_calls"] * 0.002 + costs.get("ocr_pages", 0) * 0.02
    progress(f"✅ 提取完成 → {output_path}")
    progress(f"   API: {costs['qwen_vl_calls']} 视觉 + {costs['qwen_text_calls']} 文本 + {costs.get('ocr_pages', 0)} OCR")
    progress(f"   估费: ¥{est_cost:.2f}")

    # Output path to stdout for scripts
    print(output_path)


if __name__ == '__main__':
    main()
