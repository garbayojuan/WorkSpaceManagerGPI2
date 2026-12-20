#!/usr/bin/env python3
import json
import sys

def load_components(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    comps = {}
    for c in data.get("components", []):
        name = c.get("name", "")
        group = c.get("group", "")
        version = c.get("version", "")
        key = (group + "/" + name) if group else name
        if not key:
            continue
        comps.setdefault(key, set())
        if version:
            comps[key].add(version)
    return {k: sorted(v) for k, v in comps.items()}

base_path = sys.argv[1]
curr_path = sys.argv[2]
out_md = sys.argv[3] if len(sys.argv) > 3 else "sbom-diff.md"
out_json = sys.argv[4] if len(sys.argv) > 4 else "sbom-diff.json"

base = load_components(base_path)
curr = load_components(curr_path)
added = sorted([{"name": k, "versions": curr[k]} for k in curr if k not in base], key=lambda x: x["name"])
removed = sorted([{"name": k, "versions": base[k]} for k in base if k not in curr], key=lambda x: x["name"])
changed = [{"name": k, "from": base[k], "to": curr[k]} for k in sorted(set(base) & set(curr)) if base[k] != curr[k]]

with open(out_json, "w", encoding="utf-8") as f:
    json.dump({"baseline": base_path, "current": curr_path, "added": added, "removed": removed, "changed": changed}, f, indent=2)

lines = ["### Comparativa SBOM (cambios en dependencias)", "", "- Referencia: `" + base_path + "` (" + str(len(base)) + " componentes)", "- Actual: `" + curr_path + "` (" + str(len(curr)) + " componentes)", "- Anadidos: **" + str(len(added)) + "** | Eliminados: **" + str(len(removed)) + "** | Modificados: **" + str(len(changed)) + "**"]
if added:
    lines += ["", "#### Componentes anadidos", "| Componente | Version |", "| :--- | :--- |"]
    for a in added[:30]:
        lines.append("| `" + a["name"] + "` | `" + ", ".join(a["versions"]) + "` |")
if removed:
    lines += ["", "#### Componentes eliminados", "| Componente | Version |", "| :--- | :--- |"]
    for r in removed[:30]:
        lines.append("| `" + r["name"] + "` | `" + ", ".join(r["versions"]) + "` |")
if changed:
    lines += ["", "#### Versiones modificadas", "| Componente | Antes | Ahora |", "| :--- | :--- | :--- |"]
    for ch in changed[:30]:
        lines.append("| `" + ch["name"] + "` | `" + ", ".join(ch["from"]) + "` | `" + ", ".join(ch["to"]) + "` |")
if not added and not removed and not changed:
    lines += ["", "Sin cambios en dependencias respecto a la referencia."]

with open(out_md, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("SBOM diff OK: +" + str(len(added)) + " -" + str(len(removed)) + " ~" + str(len(changed)))
