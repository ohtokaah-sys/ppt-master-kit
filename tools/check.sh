#!/usr/bin/env bash
# ppt-master-kit 最小闸：语法编译 + 导入冒烟。
# 用法: bash tools/check.sh
# 退出码: 0 = 全绿（无 FAIL、无 SKIP）；1 = 有 FAIL；2 = 有 SKIP（SKIP 不算 PASS，不再假绿）。
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

pass=0; fail=0; skip=0

echo "== [1/2] 语法：python3 -m compileall -q scripts =="
if out="$(python3 -m compileall -q scripts 2>&1)"; then
  echo "PASS compileall"
  pass=$((pass + 1))
else
  echo "FAIL compileall（scripts/ 有语法错）"
  printf '%s\n' "$out" | head -20
  fail=$((fail + 1))
fi

echo "== [2/2] 导入冒烟：scripts/ppt-dna-extract.py + scripts/dna_to_pptmaster.py =="
smoke_one() {
  local label="$1" pyfile="$2"
  local smoke rc mod pkg
  smoke="$(python3 - "$pyfile" <<'PY' 2>&1
import importlib.util, sys
p = sys.argv[1]
spec = importlib.util.spec_from_file_location("smoke_" + p.replace("/", "_").replace("-", "_").replace(".", "_"), p)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
print("import ok")
PY
)"
  rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "PASS import smoke $label"
    pass=$((pass + 1))
  elif printf '%s\n' "$smoke" | grep -q "ModuleNotFoundError"; then
    mod="$(printf '%s\n' "$smoke" | sed -n "s/.*No module named '\([^']*\)'.*/\1/p" | head -1)"
    case "$mod" in
      fitz)   pkg="pymupdf" ;;
      pptx)   pkg="python-pptx" ;;
      PIL)    pkg="pillow" ;;
      openai) pkg="openai" ;;
      *)      pkg="$mod" ;;
    esac
    echo "SKIP import smoke $label —— 缺依赖模块 $mod（SKIP 不算 PASS）"
    echo "     装法: pip install $pkg"
    skip=$((skip + 1))
  else
    echo "FAIL import smoke $label"
    printf '%s\n' "$smoke" | tail -10
    fail=$((fail + 1))
  fi
}
smoke_one "pptdnaextract" "scripts/ppt-dna-extract.py"
smoke_one "dnatopptmaster" "scripts/dna_to_pptmaster.py"

echo "SUMMARY pass=$pass fail=$fail skip=$skip"
if [ "$fail" -ne 0 ]; then exit 1; fi
if [ "$skip" -ne 0 ]; then exit 2; fi
exit 0
