#!/usr/bin/env bash
set -euo pipefail
OUT_DIR="${1:-sbom}"
WITH_IMAGES="${2:-}"
TMP_DIR="$(mktemp -d)"
trap "rm -rf $TMP_DIR" EXIT
mkdir -p "$OUT_DIR"

for entry in api-gateway:ApiGateway audit-service:AuditService booking-service:BookingService identity-service:IdentityService space-management-service:SpaceManagementService; do
  d="${entry%%:*}"
  p="${entry##*:}"
  echo "[SBOM] Publicando $d..."
  dotnet publish "services/$d/$p.csproj" -c Release --nologo -o "$TMP_DIR/publish/$d"
  syft "dir:$TMP_DIR/publish/$d" -o "cyclonedx-json=$OUT_DIR/$d.cdx.json" -o "spdx-json=$OUT_DIR/$d.spdx.json"
done

for app in web-app mobile-app; do
  echo "[SBOM] Escaneando cliente $app..."
  syft "dir:clients/$app" -o "cyclonedx-json=$OUT_DIR/$app.cdx.json" -o "spdx-json=$OUT_DIR/$app.spdx.json"
done

echo "[SBOM] Consolidando CycloneDX y generando tabla resumen..."
python3 - "$OUT_DIR" <<'PYEOF'
import glob, json, os, sys
out = sys.argv[1]
files = sorted(f for f in glob.glob(os.path.join(out, "*.cdx.json")) if not f.endswith("all.cdx.json") and not os.path.basename(f).startswith("img-"))
seen = {}
summary = ["### Resumen de SBOM (Syft)", "", "| Artefacto | Componentes |", "| :--- | ---: |"]
for path in files:
    name = os.path.basename(path).replace(".cdx.json", "")
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    comps = data.get("components", [])
    summary.append("| `" + name + "` | " + str(len(comps)) + " |")
    for c in comps:
        key = (c.get("group", ""), c.get("name", ""), c.get("version", ""))
        seen.setdefault(key, c)
merged = {"bomFormat": "CycloneDX", "specVersion": "1.5", "components": sorted(seen.values(), key=lambda x: (x.get("group", ""), x.get("name", ""), x.get("version", "")))}
with open(os.path.join(out, "workspacemanager-all.cdx.json"), "w", encoding="utf-8") as fh:
    json.dump(merged, fh, indent=2)
summary.append("")
summary.append("Total de componentes unicos consolidados (codigo/binarios): **" + str(len(seen)) + "**")
with open(os.path.join(out, "sbom-summary.md"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(summary) + "\n")
print("SBOM consolidado:", len(seen), "componentes unicos en", len(files), "artefactos")
PYEOF

if [ "$WITH_IMAGES" = "--with-images" ]; then
  for img in postgres:15-alpine quay.io/keycloak/keycloak:22.0 mailhog/mailhog:latest; do
    safe="$(echo "$img" | tr "/:" "__")"
    echo "[SBOM] Escaneando imagen $img..."
    syft "registry:$img" -o "cyclonedx-json=$OUT_DIR/img-$safe.cdx.json" -o "spdx-json=$OUT_DIR/img-$safe.spdx.json"
  done
fi
