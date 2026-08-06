#!/usr/bin/env python3
"""Batch visual analysis for ppt-redo: analyze N PDF pages via qwen-vl-max.
Features: resume from checkpoint, auto-resize large images, rate limiting, progress ETA.
Usage: python3 batch_visual_analyze.py
  - PNG_DIR and OUT_DIR set from PROJECT env or default paths
  - Skips already-analyzed pages (checks file size >100 bytes)
  - Auto-resizes PNGs >2MB via PIL to avoid API rejection"""

import base64, json, os, sys, time, urllib.request

API_KEY = open(os.path.expanduser("~/.hermes/.api_key")).read().strip()
API_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
PNG_DIR = os.environ.get("PNG_DIR", "phase0/pngs")
OUT_DIR = os.environ.get("OUT_DIR", "phase0/vision")

os.makedirs(OUT_DIR, exist_ok=True)

PROMPT = """你是一个PPT逆向工程与内容识别专家。不少于300字。

### 第N页 — {页面类型判断}

**页面文字内容**（逐行写出所有可见文字，原文照录）

**视觉布局**（背景色、标题区位置、数据区布局、图表位置）

**逐元素描述**（如有图表则详细描述；纯文字页简化为布局描述）

**配色**：背景色、主要文字色、强调色

**图表识别**（如有）：类型、X/Y轴标签与单位、数据范围、趋势方向

只输出上述内容，不要额外解释。"""

def analyze_page(page_num, max_retries=3):
    png_path = os.path.join(PNG_DIR, f"page-{page_num:03d}.jpg")
    if not os.path.exists(png_path):
        return f"[ERROR] PNG not found: {png_path}"

    with open(png_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode()

    # Auto-resize if >2MB to avoid API rejection
    if len(img_b64) > 2_800_000:
        from PIL import Image
        import io
        img = Image.open(png_path)
        ratio = min(1920/img.width, 1080/img.height, 1.0)
        if ratio < 1.0:
            img = img.resize((int(img.width*ratio), int(img.height*ratio)))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=75)
            img_b64 = base64.b64encode(buf.getvalue()).decode()

    payload = {
        "model": "qwen-vl-max",
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
                {"type": "text", "text": PROMPT.replace("{页面类型判断}", "页面")}
            ]
        }],
        "max_tokens": 2000
    }

    for attempt in range(max_retries):
        try:
            req = urllib.request.Request(
                API_URL,
                data=json.dumps(payload).encode(),
                headers={
                    "Authorization": f"Bearer {API_KEY}",
                    "Content-Type": "application/json"
                }
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read())
                return result["choices"][0]["message"]["content"]
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(5)
            else:
                return f"[ERROR] {e}"

if __name__ == "__main__":
    total = int(os.environ.get("TOTAL_PAGES", "140"))
    t0 = time.time()
    for p in range(1, total + 1):
        out_path = os.path.join(OUT_DIR, f"page_{p:03d}.md")
        if os.path.exists(out_path) and os.path.getsize(out_path) > 100:
            continue
        content = analyze_page(p)
        with open(out_path, "w") as f:
            f.write(content)
        elapsed = time.time() - t0
        eta = (elapsed / p) * (total - p) if p > 0 else 0
        print(f"[{p:3d}/{total}] {len(content):4d} chars | {elapsed:.0f}s | ETA {eta:.0f}s")
        time.sleep(0.5)
    print(f"\nDone: {total} pages in {time.time()-t0:.0f}s")
