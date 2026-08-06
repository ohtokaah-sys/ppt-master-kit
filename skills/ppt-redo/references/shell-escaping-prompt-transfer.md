# 生图提示词传递：Python subprocess > Shell

## 问题（2026-07-02 实战）

用户完整中文提示词（含具体品牌合作计划等），在通过 shell 传递时被 Agent 替换为英文短语。理由是"避免 shell 转义问题"。

## 根因

1. Shell heredoc/变量展开中，`$()`、反引号、中文引号可能触发转义
2. 凭据遮蔽系统将 f-string 中的 API key 替换为 `***`，破坏语法
3. Agent 遇到 shell 错误时，选择"简化提示词"而非"换传递方式"

## 正确做法

**生图 prompt 必须通过 Python subprocess 传递，禁止走 shell**：

```python
import subprocess
result = subprocess.run([
    'python3', 'image_gen.py',
    '--backend', 'qwen',
    prompt,  # 直接作为列表元素，无 shell 转义
], env=env, capture_output=True, text=True)
```

关键：
- `subprocess.run([...], env=env)` 而非 `os.system(f"python3 ... {prompt}")`
- prompt 作为列表元素，不经 shell 解析
- 凭据通过 `env` dict 注入，不写在命令行

## 铁律

> ⛔ 生图环节出现 shell 错误时，修传递方式，不修提示词。
