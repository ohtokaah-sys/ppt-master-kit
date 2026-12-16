# ppt-master-kit

PPT Master 增强工具链 — 设计 DNA 提取 / 映射 / 对比 / 打回重做 + 视觉逆向方法论。把 PPT 拆成三层 DNA（视觉表面 / 叙事架构 / 内容），支持「提取 → 映射 → 重建」闭环。

> 上游引擎: [PPT Master](https://github.com/HugoHe/ppt-master)（MIT, Hugo He）— 本仓库是其**增强包**，不包含引擎本体，提供 DNA 工具链与技能
> 上游 Agent 框架: [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent)

> **历史说明**：本仓在 2026-08-06 首次公开发布时以 clean tree 重建历史（清除内网路径与客户素材）；此后提交连续、未再重写。

## 5 分钟先跑最小闸

```bash
git clone https://github.com/ohtokaah-sys/ppt-master-kit && cd ppt-master-kit && bash tools/check.sh; echo "RC=$?"
```

期望末行：`SUMMARY pass=2 fail=0 skip=0`，RC=0。缺依赖时这一关会打印 `SKIP import smoke —— 缺依赖模块 <名字>` 并给出 `pip install` 装法——**SKIP 不计入 pass，也不冒充通过**。

## 这是什么

PPT 生成是黑盒——无法复用历史优秀设计、无法批量逆向、打回重做成本高。本工具链把 PPT 拆成三层 DNA（视觉表面 / 叙事架构 / 内容），让「一份好 PPT 为什么好」变成可读、可比、可复用的结构化数据，并支撑打回重做流水线。

## 能干什么

- **提取**：任给 PPTX/PDF → 三层 DNA（JSON + MD），支持断点续跑
- **映射**：DNA → 版式弹药库，给出版式、色板、字号层级
- **对比**：源 DNA vs 重建 DNA → 相似度报告，量化「重建像不像」
- **重做**：`skills/ppt-redo/` 流水线（全量重建 / 定点改页），七条铁律约束重建质量
- **机械层逆向**：不依赖视觉模型，先出结构 / 布局骨架

## 不能干什么（已知限制）

- **不含 PPT Master 引擎本体**：本仓只给 DNA 工具链与 skill，生成本体需自行安装上游引擎
- **「快速开始」第 3 步照抄必挂**：`scripts/dna_to_pptmaster.py` 顶部 `from dna_schema import validate, sget`，而 `dna_schema` **全仓不存在**（无文件、无依赖声明），需自备该模块；缺它这一步导入即 `ModuleNotFoundError`，不是「配一下就能跑」
- **视觉层依赖外部视觉模型 API**：不配置 API 只能走机械层提取，视觉表面 DNA 为空
- **仓内 `/tmp` 字面量 21 行、分布 7 个文件**（`scripts/` 与 `skills/` 的示例、批处理路径）：这些是**演示与测试路径，不是部署依赖**，部署只认 `TMPDIR`。复跑核对：`git grep -c "/tmp" -- scripts skills | awk -F: '{s+=$2}END{print s+0}'` → 现读 21（7 个文件；整仓计数会多 1 行，多的就是本条说明自己）
- `dna/` 是本地产物（样本含客户内容），不随仓发布，需自行脱敏

## 组件

| 组件 | 功能 |
|:--|:--|
| `scripts/ppt-dna-extract.py` | PPTX/PDF → 三层 DNA 提取（视觉/叙事/内容） |
| `scripts/ppt-dna-map.py` | DNA → 弹药库映射 |
| `scripts/ppt-dna-compare.py` | DNA 对比（重建质量评估） |
| `scripts/accountability_check.py` | 提取责任校验 |
| `scripts/dna_to_pptmaster.py` | DNA → 引擎注入格式转换（⚠️ 依赖仓外 `dna_schema`） |
| `scripts/ppt-mechanical-extract.py` | 机械层提取（结构/布局） |
| `skills/ppt-visual-extraction/` | 视觉描述双层提取（Mode A DNA 分析 / Mode B 单页逆向） |
| `skills/ppt-redo/` | PPT 打回重做流水线（三层架构、七条铁律） |
| `references/slide-pattern-spec.md` | 版式模式规格 |
| `tools/check.sh` | 最小闸：`compileall` + 导入冒烟（缺依赖显式 SKIP，不算 PASS） |
| `dna/` | 本地产物：运行 `scripts/ppt-dna-extract.py` 后生成，**不随仓发布**（样本含客户内容，需自行脱敏） |
| `docs/安装说明.md` | 安装 + 依赖 + 验证 |

## 工作流

```
原始 PPTX/PDF → ppt-dna-extract → DNA JSON/MD → dna_to_pptmaster → PPT Master 重建
                                                   ↑ 本地产物（运行 `ppt-dna-extract.py` 后生成，不随仓发布）指导映射
打回重做 → ppt-redo skill（7 条铁律）→ 全量重建
```

## 快速开始（真实前置）

```bash
# 1. 装依赖 —— 脚本实际 import：pptx / fitz(PyMuPDF) / PIL / openai
pip install python-pptx pymupdf pillow openai
# 2. 提取一份 PPT 的 DNA（fitz 缺了会直接 ModuleNotFoundError，不是可选依赖）
python3 scripts/ppt-dna-extract.py <your.pptx> --out dna/
# 3. 转成引擎注入格式 —— ⚠️ 依赖本地 dna_schema 模块（不在本仓，需自备），缺它这步必挂
python3 scripts/dna_to_pptmaster.py dna/<your-dna>.json > spec.md
```

第 2 步的视觉层还需要一个视觉模型 API（后端清单见 `scripts/image_sources/` 与 `docs/安装说明.md`），不配时只能拿机械层结果。

## License

MIT。本仓库仅含自研增强组件；上游引擎版权归 [PPT Master](https://github.com/HugoHe/ppt-master)（MIT, Hugo He）。
