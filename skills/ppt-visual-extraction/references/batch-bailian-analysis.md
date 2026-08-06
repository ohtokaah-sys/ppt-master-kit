# 百炼视觉批量分析代码模板

> 2026-06-25 | 50页实测验证 | 来源：ppt-visual-extraction skill
> 用途：当 vision_analyze 对 DeepSeek 不可用时，直调百炼 qwen-vl-max 做批量视觉分析

## 模式 A：逐页批量分析（布局识别 / 排版分类）

```python
import base64, json, os
import urllib.request

key = open(os.path.expanduser("~/.hermes/.api_key")).read().strip()
prompt = "描述这页PPT的视觉布局。返回JSON：{\"layout_type\":\"排版模式名\",\"structure\":\"分区结构\",\"key_elements\":\"关键元素\"}。只有JSON。"

for i in range(1, N+1):
    fn = f'sm_pptx_slide_{i:02d}.jpg'
    with open(f'/tmp/slides/{fn}', 'rb') as f:
        img_b64 = base64.b64encode(f.read()).decode()
    
    body = {
        "model": "qwen-vl-max",
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
            {"type": "text", "text": prompt}
        ]}]
    }
    
    req = urllib.request.Request(
        "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
    )
    
    resp = urllib.request.urlopen(req, timeout=30)
    data = json.loads(resp.read())
    content = data["choices"][0]["message"]["content"]
    print(f'P{i:02d}: {content}')
```

## 模式 B：简单一句话描述（快速分类）

```python
prompt = "描述这页PPT的视觉布局，20字以内。直接说排版类型。"
# 输出示例：P03: 三栏环形图流程
```

## 关键参数

| 参数 | 值 | 说明 |
|------|-----|------|
| 模型 | `qwen-vl-max` | 视觉理解最优，¥0.0015/千tokens |
| 端点 | `dashscope.aliyuncs.com/compatible-mode/v1/chat/completions` | 兼容模式端点 |
| 图片格式 | Base64 JPEG (60-170KB) | 原图需先压缩（PIL resize+RGB+JPEG quality 80） |
| 超时 | 30s | 单张~3-5s |

## 已知限制

- **不走 RateLimiter**：直调 HTTP 绕过 bailian-api 的 RateLimiter（其 sleep() 在 threading.Lock 内死锁）。并发量小时安全。
- **不传多图**：每请求 1 图。多图对话需 content 数组中放多个 image_url。
- **Base64 上限**：~2MB 编码后。超限→400 错误。务必先压缩。
