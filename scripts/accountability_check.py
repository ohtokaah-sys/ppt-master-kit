
#!/usr/bin/env python3
"""Accountability check: count N/A vs real data in mapped DNA .md files."""
import sys, re

def check(filepath):
    with open(filepath) as f:
        content = f.read()
    
    # Count table cells (| ... | pattern)
    table_lines = [l for l in content.split('\n') if l.strip().startswith('|')]
    total_cells = 0
    na_cells = 0
    
    na_patterns = ['N/A', '未提取', '未知', '未检测', '?', 'N/A |', '| N/A']
    
    for line in table_lines:
        cells = line.split('|')
        for cell in cells:
            stripped = cell.strip()
            if not stripped or stripped.startswith(':') or stripped.startswith('--'):
                continue
            total_cells += 1
            for pat in na_patterns:
                if pat == stripped:
                    na_cells += 1
                    break
    
    if total_cells == 0:
        return {"total": 0, "na": 0, "pct": 100, "pass": True, "error": "No table cells found"}
    
    real = total_cells - na_cells
    pct = round(real / total_cells * 100)
    passed = pct >= 70  # 70% threshold — N/A below this = data collection gap
    
    return {
        "total": total_cells,
        "na": na_cells,
        "real": real,
        "pct": pct,
        "pass": passed
    }

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: accountability_check.py <dna-file.md>")
        sys.exit(1)
    
    for f in sys.argv[1:]:
        r = check(f)
        status = "✅" if r["pass"] else "❌"
        print(f"{status} {f}: {r['real']}/{r['total']} ({r['pct']}%) — N/A: {r['na']}")
        if not r["pass"]:
            print(f"   ⚠️  {r['na']} N/A cells — check raw data collection")
        if r.get("error"):
            print(f"   ⚠️  {r['error']}")
