#!/usr/bin/env bash
# redo_vision_gate.sh — 铁律 7 机械执法
# 用法: bash redo_vision_gate.sh <project_dir>
# 退出码: 0=PASS（有逐页视觉分析结果） 1=FAIL（缺失或内容不足，阻断 Step 3）
# 这是 ppt-redo v3.2 铁律 7 的机械执法者。

set -euo pipefail

PROJECT_DIR="${1:-}"
if [ -z "$PROJECT_DIR" ]; then
    echo "用法: $0 <project_dir>"
    exit 1
fi

VISION_DIR="$PROJECT_DIR/phase0/vision/pages"

# 1. 目录存在
if [ ! -d "$VISION_DIR" ]; then
    echo "🔴 FAIL: 视觉分析目录不存在: $VISION_DIR"
    echo "   必须先在 Step 0 执行视觉分析（qwen-vl-max 逐页）。"
    echo "   铁律 7: 视觉分析不可跳过。"
    exit 1
fi

# 2. 有逐页分析文件（至少 1 个 .md 文件）
PAGE_FILES=$(find "$VISION_DIR" -maxdepth 1 -name "page-*.md" -type f 2>/dev/null | sort)
PAGE_COUNT=$(echo "$PAGE_FILES" | grep -c "page-" || true)

if [ "$PAGE_COUNT" -eq 0 ]; then
    echo "🔴 FAIL: $VISION_DIR 下无 page-*.md 视觉分析文件"
    echo "   视觉分析产出应存放在 phase0/vision/pages/page-01.md, page-02.md ..."
    echo "   铁律 7: 视觉分析不可跳过。"
    exit 1
fi

# 3. 每页内容 ≥ 200 字符（不是错误信息或空白）
MIN_CHARS=200
FAILED_PAGES=""
for f in $PAGE_FILES; do
    pagename=$(basename "$f")
    charcount=$(wc -c < "$f" 2>/dev/null || echo 0)
    if [ "$charcount" -lt "$MIN_CHARS" ]; then
        FAILED_PAGES="$FAILED_PAGES  $pagename ($charcount chars, need ≥$MIN_CHARS)\n"
    fi
done

if [ -n "$FAILED_PAGES" ]; then
    echo "🔴 FAIL: 以下视觉分析文件内容不足（< $MIN_CHARS 字符）:"
    echo -e "$FAILED_PAGES"
    echo "   铁律 7: 视觉分析不可产生空白或错误占位。重新执行 Step 0。"
    exit 1
fi

echo "✅ PASS: $PAGE_COUNT 页视觉分析结果就绪（每页 ≥$MIN_CHARS 字符）"
echo "   门禁通过，可进入 Step 3（生成 source.md）。"
exit 0
