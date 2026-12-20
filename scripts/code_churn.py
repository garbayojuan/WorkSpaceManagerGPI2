#!/usr/bin/env python3
import json
import subprocess
import sys
from collections import defaultdict

rev_range = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
out_md = sys.argv[2] if len(sys.argv) > 2 else "code-churn-report.md"
out_json = sys.argv[3] if len(sys.argv) > 3 else "code-churn-report.json"

raw = subprocess.check_output(["git", "log", "--numstat", "--format=COMMIT:%H", rev_range], text=True, errors="replace")

files = defaultdict(lambda: {"added": 0, "deleted": 0, "commits": 0})
seen = set()
total_commits = 0

for line in raw.splitlines():
    if line.startswith("COMMIT:"):
        total_commits += 1
        seen = set()
        continue
    parts = line.split("\t")
    if len(parts) != 3 or parts[0] == "-" or parts[1] == "-":
        continue
    added, deleted, path = int(parts[0]), int(parts[1]), parts[2]
    files[path]["added"] += added
    files[path]["deleted"] += deleted
    if path not in seen:
        files[path]["commits"] += 1
        seen.add(path)

by_dir = defaultdict(lambda: {"added": 0, "deleted": 0, "files": 0})
for path, st in files.items():
    top = path.split("/", 1)[0] if "/" in path else "(raiz)"
    by_dir[top]["added"] += st["added"]
    by_dir[top]["deleted"] += st["deleted"]
    by_dir[top]["files"] += 1

top_files = sorted([{"path": p, **s, "churn": s["added"] + s["deleted"]} for p, s in files.items()], key=lambda x: x["churn"], reverse=True)[:15]
dir_rows = sorted([{"dir": d, **s, "churn": s["added"] + s["deleted"]} for d, s in by_dir.items()], key=lambda x: x["churn"], reverse=True)

with open(out_json, "w", encoding="utf-8") as f:
    json.dump({"range": rev_range, "total_commits": total_commits, "total_files": len(files), "by_dir": dir_rows, "top_files": top_files}, f, indent=2)

lines = ["### Code Churn (" + rev_range + ")", "", "- Commits analizados: **" + str(total_commits) + "**", "- Archivos de texto modificados: **" + str(len(files)) + "**", "", "| Directorio | Archivos | +Lineas | -Lineas | Churn |", "| :--- | ---: | ---: | ---: | ---: |"]
for r in dir_rows:
    lines.append("| `" + r["dir"] + "` | " + str(r["files"]) + " | " + str(r["added"]) + " | " + str(r["deleted"]) + " | " + str(r["churn"]) + " |")
lines += ["", "#### Top 10 archivos con mayor churn", "| Archivo | Commits | +Lineas | -Lineas | Churn |", "| :--- | ---: | ---: | ---: | ---: |"]
for r in top_files[:10]:
    lines.append("| `" + r["path"] + "` | " + str(r["commits"]) + " | " + str(r["added"]) + " | " + str(r["deleted"]) + " | " + str(r["churn"]) + " |")

with open(out_md, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("Code churn OK:", total_commits, "commits,", len(files), "files ->", out_md)
