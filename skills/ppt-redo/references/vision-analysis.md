# Redo 视觉分析规范

> v2.2：ppt-redo 自建 redo 专属 prompt，不再路由到 ppt-visual-extraction（它是模板提取工具，故意隐藏品牌/数据）。

## 模型

| 用途 | 模型 | 端点 | 成本/页 |
|------|------|------|:--:|
| redo 视觉分析（唯一） | 百炼 qwen-vl-max | dashscope.aliyuncs.com/compatible-mode/v1 | ¥0.005 |
| ❌ 不可用 | 多模型 2.0 Pro | — | 不在 skill 定义内 |

## 完整 Prompt

见 `references/redo-vision-prompt.md`（最终版，不可压缩/缩短/改写）。

## 调用方式

Python urllib 直调百炼 API（兼容模式 + Base64 图片编码）：

```python
import base64, json, urllib.request

with open(f"slide_{num:02d}.png", 'rb') as f:
    img_b64 = base64.b64encode(f.read()).decode()

prompt = open("references/redo-vision-prompt.md").read().replace('{pn}', str(num))

payload = json.dumps({
    "model": "qwen-vl-max",
    "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
        {"type": "text", "text": prompt}
    ]}]
}).encode()

req = urllib.request.Request(
    "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
    data=payload,
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
)
resp = urllib.request.urlopen(req, timeout=120)
result = json.loads(resp.read())["choices"][0]["message"]["content"]
```

## 陷阱

- 🔴 **完整prompt=详细输出，压缩prompt=截断**——2026-07-02实测：完整 prompt 得 5000-7600 字，压缩版得 ~400 字。永远用 `references/redo-vision-prompt.md` 完整版，不自行压缩。
- 🔴 **qwen-vl-max 中文 OCR 不可靠**——输出可能是 □□□ 占位符。文字内容以 pptx-to-code 为准。视觉分析只管设计层（配色/布局/字体/图片识别）。
- 🔴 **落盘铁律**——视觉分析返回结果落盘时，绝对不省略、不缩写、不摘要化。完整保留 LLM 全部原始返回值。
- 🔴 **不降级多模型**——skill 定义只用百炼。不可用时报错，不退而求其次。
- 🔴 **先跑一页验证再批量**——端点/模型名/Key 任一错误 → 全量浪费。
