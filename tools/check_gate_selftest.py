#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check.sh 负向自检：注入故障，验证「skip/fail 不假绿」。

用例：
  clean      干净副本        → rc=0（skip=0 时）/ 若环境缺可选依赖则 rc=2，但 SUMMARY 必须与 rc 一致
  syntax     scripts 注入语法错 → rc=1
  missing_dep scripts 注入缺依赖 → rc=2（SKIP 不算 PASS）
用法: python3 tools/check_gate_selftest.py
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
SUMMARY_RE = re.compile(r"SUMMARY pass=(\d+) fail=(\d+) skip=(\d+)")


def run_case(mode: str):
    with tempfile.TemporaryDirectory(prefix="pmk-selftest-") as td:
        td = pathlib.Path(td)
        shutil.copytree(REPO / "scripts", td / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        (td / "tools").mkdir()
        shutil.copy2(REPO / "tools" / "check.sh", td / "tools" / "check.sh")
        if mode == "syntax":
            (td / "scripts" / "ppt-dna-extract.py").write_text("def broken(:\n    pass\n")
        elif mode == "missing_dep":
            (td / "scripts" / "ppt-dna-extract.py").write_text("import no_such_module_xyz_2026\n")
        p = subprocess.run(["bash", str(td / "tools" / "check.sh")],
                           capture_output=True, text=True)
        return p.returncode, (p.stdout or "") + (p.stderr or "")


def main() -> int:
    bad = 0
    for mode, want in (("clean", None), ("syntax", 1), ("missing_dep", 2)):
        rc, out = run_case(mode)
        m = SUMMARY_RE.search(out)
        ok = False
        note = ""
        if not m:
            note = "缺 SUMMARY 行"
        else:
            pas, fail, skip = map(int, m.groups())
            exp_rc = 1 if fail else (2 if skip else 0)
            ok = (rc == exp_rc)
            note = f"rc={rc} pass={pas} fail={fail} skip={skip} exp_rc={exp_rc}"
            if want is not None:
                ok = ok and rc == want
            if mode == "clean":
                ok = ok and fail == 0
        print(("PASS" if ok else "FAIL") + f" case={mode}  {note}")
        if not ok:
            bad += 1
            print(out[-500:])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
