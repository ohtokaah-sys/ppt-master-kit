---
name: ppt-visual-extraction
description: PPTX 视觉描述双层提取——双模式：A(DNA分析/批量学习) + B(单页逆向/详细重建)。Aspose.Slides 直渲管道，qwen3.5-omni-plus。⚠️ 本skill为**模板提取**设计——Mode B prompt 要求"不出现品牌名、产品类别"，故意隐藏具体公司名和数据值。如需保留品牌名/数据值用于PPT打回重做，请使用 `ppt-redo` skill（其 `references/redo-vision-prompt.md` 提供redo专属逆向工程prompt）。触发：提取PPT视觉/分析PPT图片/PPT视觉描述/Layer B/逆向这一页/重建这一页。
type: flow
version: 2.0
triggers:
  - "提取PPT视觉"
  - "分析PPT图片"
  - "PPT视觉描述"
  - "Layer B"
  - "视觉描述层"
  - "分析排版"
  - "提取布局模式"
  - "排版模式"
  - "PPT布局"
  - "逆向这一页"
  - "重建这一页"
  - "详细描述这一页"
  - "单页逆向工程"
  - "尽量详细描述"
  - "完美逆向"
---

# PPT 视觉描述双层提取 v2.0

## TL;DR
> ⚠️ 自动生成，请审阅

主题：📋 审阅指南 > PPT 视觉描述双层提取 v2.0 > 路由澄清（CRITICAL — 第一步）。关键点：重点段落；可跳过；数据来源。含 3 处数据点。

## 路由澄清（CRITICAL — 第一步）

本 skill 有两种模式，用途完全不同。**加载后必须先问用户选哪个**：

| 模式 | 用途 | 输出 | 适用场景 |
|------|------|------|------|
| **A: DNA 分析** | 批量学习设计模式，提取可复用模板 | B1 全页布局 + B2 聚焦图片 | 分析多页 PPT 的整体设计语言 |
| **B: 单页逆向** | 超详细描述一页，让另一个 AI 能完美重建 | 12 字段完整规格（见 `ppt-design-dna-extraction` → `references/slide-pattern-spec.md`） | 拿到一页参考图，要一模一样复刻 |

**触发词识别**：
- 含"逆向""重建""详细描述""复刻""这一页" → 默认 Mode B
- 含"提取""分析""DNA""排版""布局模式" → 默认 Mode A
- 模糊 → 用 `clarify` 问用户

**如果用户说"逆向这一页"但没有指定哪一页**：先展示页面预览（抽取每页首行文字），让用户选页码。

## 管道架构（通用）

```
PPTX → pptx_slide_img_v3.py (Aspose.Slides 直渲) → N张PNG
     → Mode A: B1全页 + B2聚焦 (批量)
     → Mode B: 单页12字段规格 (单页)
```

## Step 1: 图片提取（Aspose.Slides 直渲）

**首选**：Aspose.Slides for Python（零丢页、嵌入图片真实渲染）

```bash
# 安装依赖（一次性）
sudo apt-get install -y libgdiplus
# libssl1.1: Ubuntu 24.04 需手动安装
wget http://archive.ubuntu.com/ubuntu/pool/main/o/openssl/libssl1.1_1.1.1f-1ubuntu2_amd64.deb
sudo dpkg -i libssl1.1_1.1.1f-1ubuntu2_amd64.deb
pip install aspose-slides

# 全量导出（18页一次跑完）
DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 python3 \
  ~/$DATA_DIR/$USER/scripts/pptx_slide_img_v3.py \
  <input.pptx> --all
# 产出：/tmp/pptx_slide_01.png ... /tmp/pptx_slide_18.png
```

**环境变量**：`DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` 必需（Aspose .NET 运行时依赖）

**⚠️ 水印问题**：试用版在渲染输出中加 "Evaluation only. Created with Aspose.Slides..." 水印。B1 prompt 需加"忽略 Evaluation only 水印"指令。长期需解决 license。

**降级**：仅当 Aspose 不可用时，回退到 LibreOffice + pptx_splitter.py 逐页方案（已知丢嵌入图片风险）

## Step 2: B1 全页布局描述

- 模型：qwen3.5-omni-plus
- 方式：全部 N 页一个多图对话
- 如果上下文溢出 → 二分法自动切批（初始 batch_size=N 或 10，溢出减半）
- 每批注入前批的视觉语言摘要
- 降级信号：产出末尾标注 "⚠️ 分N批处理（上下文溢出），跨批视觉语言对比可能有精度损失"
- 无此标注 = 完整版，精度最高

**Prompt**:
```
上面是同一个PPT的N页。请：
1. 逐页描述每页的视觉布局：背景/色彩/标题区/数据区/图片/装饰
2. 指出所有页之间共同的视觉语言
3. 按页面类型分组（封面/数据/企业展示/策略/成果/收尾）
4. 分析整体视觉策略和情感叙事弧线
每页不少于80字。
```

**产出**: `b1_layout.md`

## Step 3: B2 聚焦图片描述

- 触发条件：B1 输出中提到某页有照片/插图
- 模型：qwen3.5-omni-plus
- 方式：逐页独立调用，8维度描述

**Prompt**:
```
请聚焦这张PPT页面上的图片/照片/插图（不是文字、不是数据模块），用300-500字详细描述每张图的：
1. 内容（人物/场景/物体/Logo等）
2. 如果是人物：性别、年龄感、体型、表情、动作、服装、光线、构图
3. 如果是插图/图标：风格类型、细节、色调
4. 图片在页面上的布局方式
5. 情绪与氛围
6. 摄影/插图风格判断
7. 如果这些图用于健康养生主题PPT，它们传递了什么视觉策略？
8. 色彩方案与品牌一致性
只描述视觉元素本身，不描述页面的文字内容。
```

**产出**: `b2_slideNN.md`（每页一个文件）

## 落盘铁律（Mode A + Mode B 通用） 🔴

> ⛔ **铁律：任何视觉分析返回结果落盘时，绝对不要省略、缩写、简写、或摘要化。完完整整保留 LLM 的全部原始返回值。**

**为什么**：用户说的——"你辛辛苦苦跑回来分析回来的返回值，再被你缩略简写，这是浪费。"

**具体规则**：
1. `vision_analyze` / `web_extract` / API 直调的任何视觉分析返回 → 落盘时原样保存全部内容
2. 不得以"内容太长""超过 X 字""精简为摘要""合并同类项"等任何理由截断或缩略
3. 如果返回内容确实极长（>50KB），报给用户确认是否分文件存储，不等确认不截断
4. 合并多页结果时，每页的原始返回必须完整保留，不得只保留索引/摘要

**执法者**：Agent 自觉。这是态度红线——不是技术限制。

### 提取完整性
| 检查项 | 方式 | 阈值 |
|--------|------|------|
| 页数完整性 | B1 产出章节数 vs 幻灯片数 | 不一致 → 🔴阻断 |
| 图片覆盖率 | B2 文件数 vs B1 标记有图的页数 | 不一致 → 🟡告警 |
| 维度标题 | 正则扫 B1 `/###\s*(背景|布局|标题|数据|图表|装饰|来源|风格)/` | 缺维度 → 🟡告警 |
| 字数阈值 | B2 每段字数 | <200字 → 🟡告警 |

### 管道可靠性
- `pptx_slide_img_v3.py --all` 必须产出 N 个文件（N=幻灯片数）
- 每页渲染后的 PNG 文件大小 > 50KB（过小 = 可能的空白/占位符页）
- 每步失败→阻断，不跳过

## 关键参考

- [Aspose.Slides 部署指南](references/aspose-setup.md)

- [百炼视觉批量分析代码模板](references/batch-bailian-analysis.md) — 当 vision_analyze 不可用时的替代方案

---

## Mode B: 单页逆向工程

### 触发

用户说"逆向这一页""重建这一页""详细描述这一页""把这页完美复刻出来"。

### 流程

1. **确认目标页**：如果用户未指定页码，先展示每页首行文字预览让用户选
2. **渲染目标页**：`pptx_slide_img_v3.py <input.pptx> --page N` 产出单张 PNG
3. **调用 VL 生成规格**：使用下面的 Mode B prompt
4. **输出**：12 字段完整规格（Markdown），可直接交给另一个 AI 做图像生成或 SVG/PPT 重建

### Mode B Prompt

```
你是一个PPT逆向工程专家。我只有这一页PPT的截图，我需要你把它描述到另一个AI能完美重建的程度。

请按以下结构输出：

### {ID} — {名称}

**一句话定义**：

**视觉布局**：
（用ASCII字符画表示空间关系，标注每个区域的内容类型）

**构成要素**（从上到下/从左到右，逐元素描述）：
每个要素说明：
- 位置（"距顶部X%，距左边Y%""）
- 尺寸（"占页面宽度X%""高度约Ypx"）
- 内容类型（标题/正文/图片/图表/图标/装饰）
- 样式（字号推测、字重、对齐方式、颜色角色）

**尺寸规格**：
- 页面比例
- 标题字号（推测）
- 正文字号（推测）
- 各区域占比
- 关键间距

**配色角色**：
- 背景色/背景处理方式
- 主色用在哪里
- 强调色用在哪里
- 文字色
- 如果有渐变，说明方向、起止色

**适用场景**：
（基于这页的内容类型推断）

**不适合**：

**生成提示词种子**：
\```
（英文，100-200词，纯视觉描述。不出现品牌名、产品类别。保留结构本质：布局、光影、色彩关系、元素层级。如果页面上有具体文字内容，用占位描述替代——如"title text in large bold font"而非"iPhone 16 Pro"）
\```

**逐元素详细描述**：
（这是最关键的部分。**不少于800字，不设上限**——有多少细节就写多少细节。对页面上每一个可见元素，从左上到右下，逐一编号描述。有多少个元素就写多少个。每个元素必须包含：
- 位置(x%,y%)
- 尺寸(w%×h%)
- 内容（如果是图片，描述内容构图色调风格人物特征光照——能写多详细就写多详细）
- 颜色（色值或色名）
- 字号推测
- 特殊效果（圆角半径、阴影偏移+模糊+透明度、渐变方向起止色、边框线宽+颜色、透明度、描边等）
如果页面上有文字，逐行写出可见的文字内容。
）

只输出上述结构，不要额外解释。**不要因为担心太长而省略任何细节——越详细越好。**
```

### 输出示例

见 `ppt-design-dna-extraction` → `references/slide-pattern-spec.md` 中的 T-M-22 完整示例。Mode B 输出比该示例更详细——"逐元素详细描述"段会对每个像素级元素逐一编号。

### Mode B 成本

**实测数据**（2026-06-30，qwen-vl-max，77 条规格）：
- 平均 2800 tokens/条（~800 image + ~500 text prompt + ~1500 completion）
- 输入 ¥0.003/K + 输出 ¥0.012/K = **¥0.022/条**
- 批量 165 条 ≈ ¥3.63
- 旧版 ¥0.008/条 是错的——只算了输入 images tokens，漏了输出端 ¥0.012/K 的大头

### Mode B 批量处理

参见 `references/mode-b-batch-workflow.md`（2026-06-30 实战验证：77条规格，~8分钟 VL 时间）。
合并脚本：`scripts/merge-specs-to-library.py`

### Mode B 与 Mode A 的区别

| | Mode A (DNA) | Mode B (逆向) |
|------|------|------|
| 页数 | 批量（全PPT） | 单页 |
| 深度 | 模式识别——"这是什么类型的页面" | 元素级——"每个像素是什么" |
| 输出 | 布局分类+图片描述 | 12 字段完整规格+逐元素列表 |
| 用途 | 学习设计语言 | 重建/复刻 |
| 成本 | ¥0.10-0.30/份 | ¥0.022/页 |

## 输出结构

```
<project>/sources/
  b1_layout.md          ← B1 全页布局描述
  b2_images/
    slide02.md          ← B2 聚焦图片描述
    slide06.md
    ...
```

## 模型成本参考

- B1: N页 × ~1400 image tokens + text ≈ ¥0.05-0.15
- B2: 每页 ~3000 tokens × M页 ≈ ¥0.05-0.10
- Mode B: 每页 ~2800 tokens ≈ ¥0.022/页（qwen-vl-max，输入¥0.003/K + 输出¥0.012/K）

## Pitfalls

### 陷阱 0：其他 skill 自建视觉分析管道 🔴（2026-07-02）
**症状**：ppt-redo v2.0 自带简版 vision-analysis.md，用6字段prompt + 多模型 doubao-seed-2-0-pro，产出150字/页浅层分析，不调本skill Mode B。
**影响**：精度严重不足（12字段→6字段）、模型选型错误（10倍差价+全管线不一致）、第三方AI无法复刻。
**修复**：ppt-redo v2.1 已路由到此skill。任何需要"理解PPT视觉"的skill应优先考虑本skill。
**预防**：写新skill前先搜已有skill——不要重复造更差的轮子。

### 陷阱 1：LibreOffice 嵌入图片渲染为占位符 🔴
**症状**：LibreOffice 对 PPTX 中的嵌入图片（OLE对象、EMF图等）渲染为 "Picture N..." 灰色占位符。B1 描述的是占位符而非真实图片。管道毫无感知。
**修复**：用 Aspose.Slides 直渲（已验证 18/18 全出，嵌入图真实渲染）。
**备选策略**：若 Aspose 不可用，多跑 LibreOffice 取并集（多次采样对冲渲染不确定性），占位符检测做裁判。

### 陷阱 2：Aspose.Slides 运行时依赖
**症状**：`libgdiplus` 缺失 → "Gdip threw an exception"；`libssl1.1` 缺失 → "No usable version of libssl"（Ubuntu 24.04 不自带）。
**修复**：`sudo apt install libgdiplus` + 手动安装 libssl1.1 deb + 环境变量 `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1`。

### 陷阱 3：B1 多图对话溢出
**症状**：18页一次跑通（19K tokens），但 100+ 页 PPT 可能溢出。
**应对**：二分法自动切批，不预判长度，溢出才切。

### 陷阱 4：Aspose 试用版水印
**症状**：渲染输出含 "Evaluation only. Created with Aspose.Slides..." 水印。
**影响**：视觉模型 B1 描述会含水印文字（OCR 实测可识别）。
**缓解**：B1 prompt 加"忽略 Evaluation only 水印文字"；B2 聚焦图片不受影响（水印在页边）。长期需 license。

### 陷阱 5：B1 任务漂移——内容策略分析挤占视觉描述
**症状**：B1 产出做了大量内容策略分析（"传递自信可实现感""去焦虑化赋能式呈现"），每页平均仅 327 字符视觉描述。
**根因**：prompt 开放式指令（"分析整体视觉策略和情感叙事弧线"）引发了模型的内容策略倾向。
**修复**：将 B1 拆为两个独立调用——视觉布局（约束性）用视觉模型 + 内容策略（可选）用纯 LLM 结合视觉描述+DNA 综合分析。视觉布局 prompt："只描述此幻灯片的视觉布局——背景颜色、形状类型/位置、字体大小/颜色、图片位置。不分析含义、策略或受众影响。"

### 陷阱 7：vision_analyze 对 DeepSeek 模型不兼容 🔴
**症状**：Hermes 的 vision_analyze 在 DS V4 Pro 下报 `unknown variant image_url, expected text`。DS API 不支持 image_url 消息类型。
**修复**：视觉分析必须直调百炼 qwen-vl-max API（compatible-mode 端点）。代码模式见 ppt-wechat-skill 陷阱「视觉分析必须直调百炼 API」。pip 依赖：无额外依赖——只用 Python stdlib 的 urllib + json + base64。
**优先级**：这是 blocker——vision_analyze 在当前主力模型下不可用。不要重试。

### 陷阱 8：超宽幅 PPT 图片尺寸过大 🔴
**症状**：37.8"×10.6" 超宽幅渲染的 PNG 原片 1-2MB，Base64 编码后 1.4-2.8MB——qwen-vl-max 请求体过大被拒（400 错误）。
**修复**：PIL `img.resize((1920, int(h*ratio)), LANCZOS)` + `convert('RGB')` → JPEG quality 80 → 60-170KB。24 页全量压缩 <5s。不要尝试发送原图。

### 陷阱 9：PIL RGBA→JPEG 转换失败 🔴
**症状**：`OSError: cannot write mode RGBA as JPEG`。pptx-glimpse 渲染的 PNG 为 RGBA 模式，直接 `img.save('x.jpg')` 失败。
**修复**：`Image.open(fn).convert('RGB')` 必须先转 RGB 再存 JPEG。一行修复：`img.convert('RGB').save('x.jpg', 'JPEG', quality=80)`。

### 陷阱 10：B2 触发依赖 B1 识别——覆盖率不可靠 🔴
**症状**：B2 仅覆盖 5/18 页（27.8%），DNA 报告 14 张图。
**根因**：B2 触发条件为"B1 输出中提到某页有照片/插图"，但 B1 可能遗漏图片。
**修复**（事后验证）：跑完 B2 后，用 python-pptx 提取所有图片 shape 及页面位置 → 对比 B2 覆盖页数 → 不够就补跑。不依赖 B1 准确性。

### 陷阱 11：排版模式提取——视觉分析 vs 坐标逆向双轨并行 🔴
**场景**：从参考PPT中提取可复用的排版模式时，单靠视觉分析只能得到文字描述，无法精确还原坐标。
**正确做法**：双轨并行——
1. 视觉分析（qwen-vl-max）：逐页描述布局类型、元素分区、视觉风格 → 归类去重为排版模式
2. 坐标逆向（pptx-to-code）：全量逆向 → 提取关键页的精确元素坐标
3. 合并输出：排版模式名 + 视觉结构 + 精确坐标 + 占位符映射 → 存入模板库
**产出路径**：`~/$DATA_DIR/$USER/排版模板库/排版模板库_合集_v3.md`
**已验证**：三源55页（成都24p超宽+RYE13p+生态18p）→ 18种去重模式，API成本¥~0.3

### 陷阱 13：qwen-vl-max 中文 OCR 不可靠 —— 输出 □□□ 占位符 🔴
**症状**：qwen-vl-max 对复杂中文截图输出 `□□□□` 占位符而非实际文字内容。视觉模型可以描述"这里有4个蓝色方块表示标题文本"，但无法OCR出"雀巢"或"4.02亿"。
**影响**：Mode B 产出中"页面文字内容"段可能全是占位符，无法用于内容重建。
**正确做法**：①视觉分析只管设计层（配色/布局/字体/图片识别），②文字内容走 `pptx-to-code` 机械提取。两者合并为一份文档。这就是 `ppt-redo` skill 的视觉+文字双轨架构的设计原因。
**不要尝试**：换多模型做中文OCR——PPT视觉分析统一走百炼（全管线一致，SOUL Rule 0），多模型不在此 skill 定义内。
**症状**：宣称成本 ¥0.008/条，实测 ¥0.022/条（差 2.75 倍）。根因：心算只考虑 prompt image tokens（800 × ¥0.003/K），忘了输出端 completion（~1500 × ¥0.012/K）才是大头。用户当场纠正。
**修复**：报 API 成本时必须看 usage 字段回算总价。输出端定价通常是输入 3-4 倍，漏掉=严重低估。

🟡 假设：此产出由$AGENT_NAME自动生成，未经$USER手动标注假设。
