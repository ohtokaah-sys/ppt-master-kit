# ppt-master-kit

PPT Master 增强工具链 — 设计 DNA 提取/映射/重做 + 视觉逆向方法论。

> 上游引擎: [PPT Master](https://github.com/HugoHe/ppt-master)（MIT, Hugo He）— 本仓库是其**增强包**，不包含引擎本体，提供 DNA 工具链与技能
> 上游 Agent 框架: [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent)

## 解决的问题

PPT 生成是黑盒——无法复用历史优秀设计、无法批量逆向、打回重做成本高。本工具链把 PPT 拆成三层 DNA（视觉表面/叙事架构/内容），支持提取→映射→重建闭环。

## 组件

| 组件 | 功能 |
|:--|:--|
| `scripts/ppt-dna-extract.py` | PPTX/PDF → 三层 DNA 提取（视觉/叙事/内容） |
| `scripts/ppt-dna-map.py` | DNA → 弹药库映射 |
| `scripts/ppt-dna-compare.py` | DNA 对比（重建质量评估） |
| `scripts/accountability_check.py` | 提取责任校验 |
| `scripts/dna_to_pptmaster.py` | DNA → 引擎注入格式转换 |
| `scripts/ppt-mechanical-extract.py` | 机械层提取（结构/布局） |
| `skills/ppt-visual-extraction/` | 视觉描述双层提取（Mode A DNA 分析 / Mode B 单页逆向） |
| `skills/ppt-redo/` | PPT 打回重做流水线（三层架构、七条铁律） |
| `references/slide-pattern-spec.md` | 版式模式规格 |
| `dna/` | 本地产物：运行 `scripts/ppt-dna-extract.py` 后生成，**不随仓发布**（样本含客户内容，需自行脱敏） |
| `docs/安装说明.md` | 安装 + 依赖 + 验证 |

## 工作流

```
原始 PPTX/PDF → ppt-dna-extract → DNA JSON/MD → dna_to_pptmaster → PPT Master 重建
                                                   ↑ 本地产物（运行 `ppt-dna-extract.py` 后生成，不随仓发布）指导映射
打回重做 → ppt-redo skill（7 条铁律）→ 全量重建
```

## 快速开始

```bash
# 1. 安装依赖
pip install python-pptx
# 2. 提取一份 PPT 的 DNA
python3 scripts/ppt-dna-extract.py <your.pptx> --out dna/
# 3. 注入引擎（需先装上游 PPT Master）
python3 scripts/dna_to_pptmaster.py dna/<your-dna>.json > spec.md
```

## License

MIT。本仓库仅含自研增强组件；上游引擎版权归 [PPT Master](https://github.com/HugoHe/ppt-master)（MIT, Hugo He）。
