#!/usr/bin/env python3
import argparse, html, json, os, re, statistics, subprocess, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

MARKER = re.compile(r"<!--\s*dora-deploy:([^\s>]+)\s*-->")

def parse_iso(ts):
    if not ts: return None
    v = ts.strip()
    if v.endswith("Z"): v = v[:-1] + "+00:00"
    d = datetime.fromisoformat(v)
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)

def fmt_dur(sec):
    if sec is None: return "N/A"
    s = max(0, int(round(sec)))
    if s < 60: return "{0} s".format(s)
    m, s = divmod(s, 60)
    if m < 60: return "{0} m {1} s".format(m, s)
    h, m = divmod(m, 60)
    if h < 24: return "{0} h {1} m".format(h, m)
    d, h = divmod(h, 24)
    return "{0} d {1} h".format(d, h)

def detect_repo():
    r = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if r: return r
    out = subprocess.check_output(["git", "remote", "get-url", "origin"], text=True).strip()
    m = re.search(r"github\.com[:/]([^/]+/[^/.]+)(?:\.git)?$", out)
    if not m: raise SystemExit("ERROR: pass --repo owner/name")
    return m.group(1)

def api_get(url, token, paged=True):
    hdrs = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "dora-poc"}
    if token: hdrs["Authorization"] = "Bearer " + token
    if not paged:
        with urllib.request.urlopen(urllib.request.Request(url, headers=hdrs), timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    items, nxt = [], url
    while nxt:
        try:
            with urllib.request.urlopen(urllib.request.Request(nxt, headers=hdrs), timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                link = resp.headers.get("Link", "")
        except urllib.error.HTTPError as e:
            raise SystemExit("ERROR API {0}: {1}".format(e.code, e.read().decode("utf-8", "replace")[:250]))
        items.extend(data if isinstance(data, list) else [data])
        m = re.search(r"<([^>]+)>;\s*rel=\"next\"", link)
        nxt = m.group(1) if m else None
    return items

def git_range(base_sha, head_sha):
    for extra in (["--no-merges"], []):
        try:
            out = subprocess.check_output(["git", "log"] + extra + ["--format=%H|%cI|%s", base_sha + ".." + head_sha], text=True, stderr=subprocess.DEVNULL).strip()
            if out:
                return [{"sha": p[0], "date": parse_iso(p[1]), "msg": p[2]} for ln in out.splitlines() for p in [ln.split("|", 2)] if len(p) == 3]
        except Exception:
            return None
    return []

def first_commit(repo, token, base_ref, head_sha):
    if base_ref:
        rows = git_range(base_ref, head_sha)
        if rows is None:
            try:
                eb, eh = urllib.parse.quote(base_ref, safe=""), urllib.parse.quote(head_sha, safe="")
                cs = api_get("https://api.github.com/repos/{0}/compare/{1}...{2}".format(repo, eb, eh), token, False).get("commits", [])
                nm = [c for c in cs if len(c.get("parents", [])) <= 1] or cs
                if nm:
                    c0 = nm[0]
                    return parse_iso(c0["commit"]["committer"]["date"]), c0["sha"][:7], "api-compare {0}..{1}".format(base_ref[:7], head_sha[:7])
            except Exception: pass
        elif rows:
            o = rows[-1]
            return o["date"], o["sha"][:7], "git-range {0}..{1}".format(base_ref[:7], head_sha[:7])
    try:
        out = subprocess.check_output(["git", "log", "-n", "1", "--format=%H|%cI", head_sha], text=True, stderr=subprocess.DEVNULL).strip()
        if out:
            sha, dt = out.split("|", 1)
            return parse_iso(dt), sha[:7], "git-head-commit"
    except Exception: pass
    try:
        c = api_get("https://api.github.com/repos/{0}/commits/{1}".format(repo, head_sha), token, False)
        return parse_iso(c["commit"]["committer"]["date"]), head_sha[:7], "api-head-commit"
    except Exception:
        return None, head_sha[:7], "unavailable"

def deploy_key(issue):
    body = issue.get("body") or ""
    m = MARKER.search(body) or re.search(r"Deploy ref:\s*`([^`]+)`", body)
    return m.group(1).strip() if m else None

def compute(deployments, cf_issues, inc_issues, repo, token, env_name, days, now_dt):
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    cutoff = now_dt - timedelta(days=days)
    ev = []
    for d in deployments:
        sts = sorted(d.get("_statuses", []), key=lambda s: parse_iso(s.get("created_at")) or epoch)
        if not sts: continue
        last = sts[-1]
        if last.get("state") not in ("success", "failure", "error"): continue
        pl = d.get("payload") or {}
        if isinstance(pl, str):
            try: pl = json.loads(pl)
            except Exception: pl = {}
        ev.append({"id": d.get("id"), "key": pl.get("release_tag") or d.get("ref") or d.get("sha", "")[:7], "sha": d.get("sha", ""), "state": last["state"], "at": parse_iso(last.get("created_at")), "base": pl.get("base_ref") or "", "sim": bool(pl.get("simulated_failure"))})
    ev.sort(key=lambda x: x["at"] or epoch)
    ok = [x for x in ev if x["state"] == "success"]
    ok_w = [x for x in ok if x["at"] and x["at"] >= cutoff]
    lt_rows, prev = [], None
    for dep in ok:
        f_dt, f_sha, meth = first_commit(repo, token, prev or dep["base"], dep["sha"])
        ls = max(0.0, (dep["at"] - f_dt).total_seconds()) if (f_dt and dep["at"]) else None
        lt_rows.append({"key": dep["key"], "sha": dep["sha"][:7], "first_sha": f_sha, "first_at": f_dt.isoformat() if f_dt else None, "deployed_at": dep["at"].isoformat() if dep["at"] else None, "sec": round(ls, 1) if ls is not None else None, "human": fmt_dur(ls), "method": meth})
        prev = dep["sha"]
    lv = [r["sec"] for r in lt_rows if r["sec"] is not None]
    keys = {x["key"] for x in ev}
    shas = {x["sha"][:7] for x in ev if x["sha"]}
    failed = {x["key"] for x in ev if x["state"] in ("failure", "error")}
    unmatched = []
    for i in cf_issues:
        mk = deploy_key(i)
        if mk and mk in keys: failed.add(mk)
        elif mk and mk[:7] in shas: failed.add(next(x["key"] for x in ev if x["sha"][:7] == mk[:7]))
        else: unmatched.append(i.get("number"))
    cf_num, cf_den = len(failed) + len(unmatched), len(ev)
    inc_rows, durs, open_n = [], [], 0
    for i in sorted(inc_issues, key=lambda x: x.get("created_at") or ""):
        c_dt = parse_iso(i.get("created_at"))
        cl_dt = parse_iso(i.get("closed_at")) if i.get("state") == "closed" else None
        ds = max(0.0, (cl_dt - c_dt).total_seconds()) if (cl_dt and c_dt) else None
        if ds is not None: durs.append(ds)
        elif i.get("state") == "open": open_n += 1
        inc_rows.append({"num": i.get("number"), "title": i.get("title", ""), "state": i.get("state", ""), "key": deploy_key(i) or "", "created_at": c_dt.isoformat() if c_dt else None, "closed_at": cl_dt.isoformat() if cl_dt else None, "sec": round(ds, 1) if ds is not None else None, "human": fmt_dur(ds) if ds is not None else "abierta"})
    return {
        "generated_at": now_dt.isoformat(), "repo": repo, "environment": env_name, "window_days": days,
        "df": {"total_eval": len(ev), "ok_total": len(ok), "ok_window": len(ok_w), "per_week": round(len(ok_w) / (days / 7.0), 2), "per_month": round(len(ok_w) * (30.0 / days), 2)},
        "ltfc": {"n": len(lv), "median_s": round(statistics.median(lv), 1) if lv else None, "median": fmt_dur(statistics.median(lv)) if lv else "N/A", "mean": fmt_dur(statistics.mean(lv)) if lv else "N/A", "min": fmt_dur(min(lv)) if lv else "N/A", "max": fmt_dur(max(lv)) if lv else "N/A", "rows": lt_rows},
        "cfr": {"failed": cf_num, "total": cf_den, "pct": round(cf_num / cf_den * 100.0, 1) if cf_den else None, "failed_keys": sorted(failed), "tickets": len(cf_issues)},
        "mttr": {"closed": len(durs), "open": open_n, "mean_s": round(statistics.mean(durs), 1) if durs else None, "mean": fmt_dur(statistics.mean(durs)) if durs else "N/A", "median": fmt_dur(statistics.median(durs)) if durs else "N/A", "rows": inc_rows},
        "deployments": [{"key": x["key"], "sha": x["sha"][:7], "state": x["state"], "sim": x["sim"], "at": x["at"].isoformat() if x["at"] else None} for x in ev],
    }

def to_md(m):
    df, lt, cf, mt = m["df"], m["ltfc"], m["cfr"], m["mttr"]
    cfr_s = "{0}%".format(cf["pct"]) if cf["pct"] is not None else "N/A"
    out = ["### Metricas DORA ({0}) — `{1}`".format(m["environment"], m["repo"]), "", "- Generado: `{0}` (ventana DF: **{1} dias**)".format(m["generated_at"], m["window_days"]), "", "| Metrica DORA | Valor | Detalle |", "| :--- | :--- | :--- |", "| **3.a Deployment Frequency** | **{0}** exitosos ({1}/sem · {2}/mes) | Historico: {3}/{4} |".format(df["ok_window"], df["per_week"], df["per_month"], df["ok_total"], df["total_eval"]), "| **3.b Lead Time for Changes** | Mediana **{0}** | Media: {1} · Min: {2} · Max: {3} (n={4}) |".format(lt["median"], lt["mean"], lt["min"], lt["max"], lt["n"]), "| **3.c Change Failure Rate** | **{0}** ({1}/{2}) | Fallos dedup: {3} · Tickets `change-failure`: {4} |".format(cfr_s, cf["failed"], cf["total"], len(cf["failed_keys"]), cf["tickets"]), "| **3.d MTTR** | Media **{0}** | Mediana: {1} · Cerradas: {2} · Abiertas: {3} |".format(mt["mean"], mt["median"], mt["closed"], mt["open"]), ""]
    if m["deployments"]:
        out += ["#### Despliegues", "", "| Version | SHA | Estado | Simulado | Fecha UTC |", "| :--- | :--- | :--- | :--- | :--- |"]
        out += ["| `{0}` | `{1}` | `{2}` | {3} | `{4}` |".format(d["key"], d["sha"], d["state"], "si" if d["sim"] else "no", d["at"]) for d in m["deployments"]]
        out.append("")
    if lt["rows"]:
        out += ["#### Lead Time por release", "", "| Version | Primer commit | Despliegue UTC | Lead Time | Metodo |", "| :--- | :--- | :--- | :--- | :--- |"]
        out += ["| `{0}` | `{1}` ({2}) | `{3}` | **{4}** | `{5}` |".format(r["key"], r["first_sha"], r["first_at"], r["deployed_at"], r["human"], r["method"]) for r in lt["rows"]]
        out.append("")
    if mt["rows"]:
        out += ["#### Incidencias (ticketing: `incident`)", "", "| Ticket | Version | Estado | Alerta UTC | Cierre UTC | MTTR |", "| :--- | :--- | :--- | :--- | :--- | :--- |"]
        out += ["| #{0} {1} | `{2}` | `{3}` | `{4}` | {5} | **{6}** |".format(i["num"], i["title"], i["key"], i["state"], i["created_at"], "`{0}`".format(i["closed_at"]) if i["closed_at"] else "—", i["human"]) for i in mt["rows"]]
        out.append("")
    return "\n".join(out)

def to_html(m):
    df, lt, cf, mt = m["df"], m["ltfc"], m["cfr"], m["mttr"]
    cfr_s = "{0}%".format(cf["pct"]) if cf["pct"] is not None else "N/A"
    dr = "".join("<tr><td><code>{0}</code></td><td><code>{1}</code></td><td class=\"s-{2}\">{2}</td><td>{3}</td></tr>".format(html.escape(d["key"]), html.escape(d["sha"]), html.escape(d["state"]), html.escape(d["at"] or "")) for d in m["deployments"])
    lr = "".join("<tr><td><code>{0}</code></td><td><code>{1}</code></td><td>{2}</td><td><b>{3}</b></td></tr>".format(html.escape(r["key"]), html.escape(r["first_sha"]), html.escape(r["method"]), html.escape(r["human"])) for r in lt["rows"])
    ir = "".join("<tr><td>#{0} {1}</td><td><code>{2}</code></td><td>{3}</td><td><b>{4}</b></td></tr>".format(i["num"], html.escape(i["title"]), html.escape(i["key"]), html.escape(i["state"]), html.escape(i["human"])) for i in mt["rows"])
    css = "body{font-family:Segoe UI,Arial,sans-serif;background:#f4f6f9;margin:0;padding:24px;color:#1f2328}.w{max-width:980px;margin:0 auto}header{background:#1b365d;color:#fff;padding:16px 20px;border-radius:10px;margin-bottom:16px}header h1{margin:0;font-size:20px}header p{margin:4px 0 0;color:#cbd5e1;font-size:12px}.g{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px}.c{background:#fff;border:1px solid #d0d7de;border-top:4px solid #1f5f99;border-radius:8px;padding:12px}.l{font-size:11px;color:#57606a;font-weight:700;text-transform:uppercase}.v{font-size:22px;font-weight:700;color:#1b365d;margin:5px 0 3px}.b{font-size:12px;color:#57606a}.s{background:#fff;border:1px solid #d0d7de;border-radius:8px;padding:14px;margin-bottom:12px}h2{font-size:14px;color:#1b365d;margin:0 0 8px}table{width:100%;border-collapse:collapse;font-size:13px}th,td{padding:6px 8px;border-bottom:1px solid #e5e7eb;text-align:left}th{background:#f6f8fa;color:#1b365d}.s-success{color:#2b7a4b;font-weight:700}.s-failure,.s-error{color:#b84a39;font-weight:700}"
    return "<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\"><title>DORA {0}</title><style>{1}</style></head><body><div class=\"w\"><header><h1>Panel DORA — {0}</h1><p>Entorno: {2} · Ventana DF: {3} dias · {4}</p></header><div class=\"g\"><div class=\"c\"><div class=\"l\">3.a DF</div><div class=\"v\">{5}</div><div class=\"b\">{6}/sem · {7}/mes</div></div><div class=\"c\"><div class=\"l\">3.b LTFC (p50)</div><div class=\"v\">{8}</div><div class=\"b\">Media: {9}</div></div><div class=\"c\"><div class=\"l\">3.c CFR</div><div class=\"v\">{10}</div><div class=\"b\">{11}/{12} despl.</div></div><div class=\"c\"><div class=\"l\">3.d MTTR</div><div class=\"v\">{13}</div><div class=\"b\">Cerr.: {14} · Ab.: {15}</div></div></div><div class=\"s\"><h2>Despliegues</h2><table><tr><th>Version</th><th>SHA</th><th>Estado</th><th>Fecha UTC</th></tr>{16}</table></div><div class=\"s\"><h2>Lead Time</h2><table><tr><th>Version</th><th>1er commit</th><th>Metodo</th><th>Lead Time</th></tr>{17}</table></div><div class=\"s\"><h2>Incidencias</h2><table><tr><th>Ticket</th><th>Version</th><th>Estado</th><th>MTTR</th></tr>{18}</table></div></div></body></html>".format(html.escape(m["repo"]), css, html.escape(m["environment"]), m["window_days"], html.escape(m["generated_at"]), df["ok_window"], df["per_week"], df["per_month"], html.escape(lt["median"]), html.escape(lt["mean"]), html.escape(cfr_s), cf["failed"], cf["total"], html.escape(mt["mean"]), mt["closed"], mt["open"], dr, lr, ir)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", default="")
    p.add_argument("--env", default="production")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--out-dir", default="dora")
    p.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    a = p.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    repo = a.repo or detect_repo()
    ee = urllib.parse.quote(a.env, safe="")
    deps = api_get("https://api.github.com/repos/{0}/deployments?environment={1}&per_page=100".format(repo, ee), a.token)
    for d in deps:
        d["_statuses"] = api_get(d["statuses_url"] + "?per_page=100", a.token) if d.get("statuses_url") else []
    cf = [i for i in api_get("https://api.github.com/repos/{0}/issues?state=all&labels=change-failure&per_page=100".format(repo), a.token) if "pull_request" not in i]
    inc = [i for i in api_get("https://api.github.com/repos/{0}/issues?state=all&labels=incident&per_page=100".format(repo), a.token) if "pull_request" not in i]
    m = compute(deps, cf, inc, repo, a.token, a.env, a.days, datetime.now(timezone.utc))
    open(os.path.join(a.out_dir, "dora-metrics.json"), "w", encoding="utf-8").write(json.dumps(m, indent=2, ensure_ascii=False))
    open(os.path.join(a.out_dir, "dora-report.md"), "w", encoding="utf-8").write(to_md(m))
    open(os.path.join(a.out_dir, "dora-dashboard.html"), "w", encoding="utf-8").write(to_html(m))
    c = m["cfr"]
    print("DORA OK: DF={0} | LTFC={1} | CFR={2} | MTTR={3}".format(m["df"]["ok_window"], m["ltfc"]["median"], "{0}%".format(c["pct"]) if c["pct"] is not None else "N/A", m["mttr"]["mean"]))

if __name__ == "__main__": main()
