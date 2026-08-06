# pptx-to-code 微调 — 详细流程

## 适用场景

- 改动 <20% 页
- 改动类型：文字替换、数字更新、图片替换、坐标微调、颜色修改
- 无需换风格、换模板、增删页

## 标准工作流

### Step 1: 反向工程原PPTX

```bash
python3 ~/$DATA_DIR/$USER/scripts/pptx-to-code.py <原PPTX> /tmp/redo_orig.py
```

### Step 2: 定位目标元素

```bash
# 找文字
grep "text = " /tmp/redo_orig.py

# 找坐标
grep "Inches(" /tmp/redo_orig.py

# 找颜色
grep "RGBColor(" /tmp/redo_orig.py

# 找图片
grep "IMAGE_" /tmp/redo_orig.py

# 找段落格式
grep "space_\|alignment\|PP_ALIGN" /tmp/redo_orig.py
```

### Step 3: 按改动映射表修改代码

常见修改模式：

```python
# 改文字
run.text = '旧文字' → run.text = '新文字'

# 改坐标（上移0.5英寸）
Inches(5.5), Inches(3.5) → Inches(5.5), Inches(3.0)

# 改颜色
RGBColor(0x94, 0xA3, 0xB8) → RGBColor(0x00, 0x91, 0xBC)

# 改字号
run.font.size = Pt(12)  # 添加或修改字号

# 改图片路径
IMAGE_image1 = "../media/image1.png" → IMAGE_image1 = "/tmp/redo_images/new_img.jpg"

# 删除元素（需要XML操作，见 pptx-to-code skill 手动移除元素章节）
```

### Step 4: 准备替换图片

```bash
# 生成新图
python3 ~/.hermes/scripts/volc_image_gen.py "<prompt>" --size 3k --ratio 16:9

# 解析输出 → 下载
curl -sL -o /tmp/redo_images/img{N}.jpg "<url>"

# 修改代码中的图片路径
# IMAGE_image1 = "../media/image1.png" → IMAGE_image1 = "/tmp/redo_images/img1.jpg"
```

### Step 5: 逐页重建验证

```bash
# 改一页 → 跑一次 → 检查
python3 /tmp/redo_orig.py
ls -lh /tmp/redo_output.pptx
```

**铁律：改一页跑一页。** 不批量改完全部再跑——某页出错难定位。

### Step 6: 最终交付

```bash
bash ~/$MEDIA_DIR/send-media-safe.sh /tmp/redo_output.pptx
```

## 常见陷阱

- 🔴 **图片路径必须改**：pptx-to-code 生成的 `IMAGE_xxx = "../media/image1.png"` 指向PPTX内部路径，运行时不存在。必须 `cp` 实际图片到 `/tmp/redo_images/` 并改代码。
- 🔴 **字体继承链**：如果原PPT某文字缺 `font.size`，它从幻灯片母版继承字号。生成的代码可能缺失 `run.font.size = Pt(xx)`——需手动补充。
- 🔴 **不支持元素**：grpSp/cxnSp/图表/SmartArt → 生成TODO注释。微调路径无法处理这些元素。
- 🟡 **段落格式覆盖度**（v1.2）：spcAft/spcBef/lnSpc/algn 已支持。marL/indent/bullets 暂不支持——修改段落缩进需手动写XML。
- 🔴 **坐标越界**：16:9幻灯片 = 13.333×7.5in。修改坐标时不要超出此范围。
- 🟡 **改完后原PPT的部分元素可能在视觉上不协调**：因为只改了局部，新内容和旧风格的对比可能突兀。这是微调的已知代价——如果要整体协调，考虑重构路径。
