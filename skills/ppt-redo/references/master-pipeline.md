# PPT Master 全量重建 — 详细流程

## source.md 模板

```markdown
# {项目名称}

## 🎯 全局说明
**任务**：基于原PPT内容和修改意见，重新生成完整PPT。
**原PPT**：{原文件名}，共 {N} 页
**修改方案摘要**：{一句话}

## 🎨 设计要求
- 配色方案：{从视觉DNA提取}
- 排版密度：{高/中/低}
- 图片风格：{写实/科技/人文}
- 字体层级：{标题/正文/注释字号}
- **反面案例**：不要 {要改掉的风格问题}
- **默认华丽繁复**，非极简扁平

## 📄 逐页内容
### Slide 1: {标题}
**状态**：[保留原样 / 修改 / 重做]
**内容**：...
**图片**：{场景/风格/构图描述}

## 🆕 新增页
...

## ❌ 删除页
...

## 📊 数据来源
...
```

## 生图流程（逐张落盘 + 中断恢复）

```python
import os, json, subprocess, glob

IMAGES_DIR = "/tmp/redo_<timestamp>/phase4/images"
os.makedirs(IMAGES_DIR, exist_ok=True)

def gen_image(img_id, prompt):
    """生成单张图 → 落盘 → 已存在则跳过"""
    out_path = f"{IMAGES_DIR}/img_{img_id:02d}.jpg"
    
    # 中断恢复
    if os.path.exists(out_path):
        print(f"  图片 {img_id}: 跳过（已生成）")
        # 重新解析上次结果
        with open(f"{out_path}.meta", 'r') as f:
            meta = json.load(f)
        return meta
    
    result = subprocess.run(
        ["python3", os.path.expanduser("~/.hermes/scripts/volc_image_gen.py"),
         prompt, "--size", "3k", "--ratio", "16:9"],
        capture_output=True, text=True, timeout=180
    )
    
    # 解析 __RESULT__ JSON
    for line in result.stdout.strip().split('\n'):
        if line.startswith('__RESULT__'):
            parsed = json.loads(line[len('__RESULT__'):])
            if parsed['status'] == 'ok':
                subprocess.run(["curl", "-sL", "-o", out_path, parsed['url']], check=True)
                meta = {"status": "ok", "url": parsed['url'], "path": out_path}
                with open(f"{out_path}.meta", 'w') as f:
                    json.dump(meta, f)
                return meta
            else:
                # 失败→记录但继续
                meta = {"status": "failed", "error": parsed.get('error','')}
                with open(f"{out_path}.meta", 'w') as f:
                    json.dump(meta, f)
                return meta
    
    # 解析失败
    meta = {"status": "failed", "error": "parse_error"}
    with open(f"{out_path}.meta", 'w') as f:
        json.dump(meta, f)
    return meta

# 主循环：逐张生成
for img_id, prompt in image_requests:
    gen_image(img_id, prompt)
    # 如果失败→降级百炼 qwen-image-max→再试一次
    # 百炼也挂→降级豆包网页版→记录
```

## PPT Master 调用

```bash
cd ~/ppt-master && export PATH=~/.npm-global/bin:$PATH && \
  ANTHROPIC_BASE_URL="http://127.0.0.1:8080" \
  ANTHROPIC_MODEL="deepseek-chat" \
  ANTHROPIC_AUTH_TOKEN="noop" \
  ANTHROPIC_DEFAULT_OPUS_MODEL="deepseek-chat" \
  ANTHROPIC_DEFAULT_SONNET_MODEL="deepseek-chat" \
  ANTHROPIC_DEFAULT_HAIKU_MODEL="deepseek-chat" \
  CLAUDE_CODE_SUBAGENT_MODEL="deepseek-chat" \
  echo '把 projects/<name>/source.md 做成 PPT，图片已预生成' | \
  claude -p --dangerously-skip-permissions --add-dir ~/ppt-master
```

## 陷阱

- 🔴 **anthropic_adapter必须运行**：`curl http://127.0.0.1:8080/health`
- 🔴 **Claude Code --add-dir必须指向ppt-master根目录**
- 🔴 **百炼欠费→降级链缩短**：跳过百炼
- 🔴 **生图中断恢复**：检查 `img_NN.jpg` + `.meta` 是否存在→跳过
