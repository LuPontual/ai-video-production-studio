#!/usr/bin/env python3
"""Performance feedback loop helpers (stdlib only).

Links verified social performance data (Creative Performance Ledger, exported from Metricool by the
Reel Doctor skill) to production jobs. See docs/specs/performance-loop.md.

Usage:
  python3 studio/core/performance_brief.py baseline --ledger LEDGER.json --brand personal-brand [--content-line lullia_ai]
  python3 studio/core/performance_brief.py validate BRIEF.json --ledger LEDGER.json [--brand lullia]
  python3 studio/core/performance_brief.py diagnose --ledger LEDGER.json --piece PIECE_ID [--cohort content_line|brand]
  python3 studio/core/performance_brief.py ingest --ledger LEDGER.json --rows METRICOOL_ROWS.json --fields IGRE01,IGRE06,... \
          --brand personal-brand --read-at 2026-12-06 [--kind instagram_reel]

Rules enforced:
  * Numbers come only from the ledger (no defaults, no invented benchmarks).
  * One brand per brief; the baseline cohort must belong to that brand.
  * Cohorts with n < 5 are reported as "directional".
Exit code 0 = ok, 1 = validation errors, 2 = usage/data error.
"""
import argparse
import json
import statistics
import sys

PLATFORMS = {"instagram_reels", "tiktok", "youtube_shorts", "youtube", "linkedin_video", "linkedin_carousel", "instagram_carousel"}
HOOK_TYPES = {"contrarian", "number", "visual_paradox", "before_after", "role_question", "demonstration", "other"}
CTA_TYPES = {"follow", "share", "save", "comment_keyword", "dm_keyword", "link"}
HYP_STATUS = {"open", "supported", "not_supported", "inconclusive"}
METRICS = ("skip_rate_3s_pct", "avg_watch_time_s", "engagement_rate_pct", "views", "reach")
DIRECTIONAL_N = 5
SKIP_DELTA_PP = 5.0


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def pieces_for(ledger, brand, content_line=None):
    out = [p for p in ledger.get("pieces", []) if p.get("brand") == brand]
    if content_line:
        out = [p for p in out if p.get("content_line") == content_line]
    return out


def cohort_stats(pieces):
    stats = {"n": len(pieces)}
    for m in METRICS:
        vals = [p["metrics"][m] for p in pieces if p.get("metrics", {}).get(m) is not None]
        stats[f"median_{m}"] = round(statistics.median(vals), 1) if vals else None
    stats["evidence"] = "directional" if len(pieces) < DIRECTIONAL_N else "baseline"
    return stats


def cmd_baseline(a):
    ledger = load(a.ledger)
    ps = pieces_for(ledger, a.brand, a.content_line)
    if not ps:
        print(json.dumps({"error": f"no ledger pieces for brand={a.brand} content_line={a.content_line}"}))
        return 2
    print(json.dumps({"brand": a.brand, "content_line": a.content_line, "source": ledger.get("schema"),
                      "ledger_generated": ledger.get("generated"), **cohort_stats(ps)}, indent=2, ensure_ascii=False))
    return 0


def validate_brief(b, ledger, brand=None):
    errs, warns = [], []
    for k in ("brand", "content_line", "platforms", "baseline_ref", "kpis", "hypotheses_tested"):
        if k not in b:
            errs.append(f"missing required field: {k}")
    if errs:
        return errs, warns
    if brand and b["brand"] != brand:
        errs.append(f"brief brand '{b['brand']}' != job brand '{brand}' (brand isolation)")
    bad = set(b["platforms"]) - PLATFORMS
    if not b["platforms"] or bad:
        errs.append(f"invalid platforms: {sorted(bad) or 'empty'}")
    ref = b["baseline_ref"]
    for k in ("source", "read_at", "cohort", "n"):
        if k not in ref:
            errs.append(f"baseline_ref missing {k}")
    if ledger is not None and "n" in ref:
        ps = pieces_for(ledger, b["brand"], b["content_line"] if ref.get("cohort") == "content_line" else None)
        st = cohort_stats(ps)
        if st["n"] == 0:
            errs.append(f"no ledger data for brand '{b['brand']}' cohort '{ref.get('cohort')}': baseline cannot be verified")
        else:
            if ref["n"] != st["n"]:
                warns.append(f"baseline_ref.n={ref['n']} but ledger has n={st['n']} (refresh the brief)")
            for field, key in (("skip_rate_3s_pct", "median_skip_rate_3s_pct"), ("avg_watch_time_s", "median_avg_watch_time_s"),
                               ("engagement_rate_pct", "median_engagement_rate_pct")):
                v = ref.get(field)
                if v is not None and st[key] is not None and abs(v - st[key]) > 0.05:
                    errs.append(f"baseline_ref.{field}={v} does not match ledger median {st[key]} (numbers must come from the ledger)")
            if st["n"] < DIRECTIONAL_N:
                warns.append(f"cohort n={st['n']} < {DIRECTIONAL_N}: targets are directional, not benchmarks")
    if "primary" not in b["kpis"] or not {"metric", "target"} <= set(b["kpis"].get("primary", {})):
        errs.append("kpis.primary needs metric and target")
    hyps = b["hypotheses_tested"]
    if not 1 <= len(hyps) <= 3:
        errs.append("hypotheses_tested must have 1..3 items")
    if sum(1 for h in hyps if h.get("role") == "primary") != 1:
        errs.append("exactly one primary hypothesis required")
    for h in hyps:
        for k in ("id", "statement", "metric", "role"):
            if k not in h:
                errs.append(f"hypothesis missing {k}: {h}")
        if h.get("status", "open") not in HYP_STATUS:
            errs.append(f"invalid hypothesis status: {h.get('status')}")
    hook = b.get("hook", {})
    if hook.get("window_s", 0) > 3:
        errs.append("hook.window_s must be <= 3")
    if len(hook.get("on_screen_text", "")) > 60:
        errs.append("hook.on_screen_text longer than 60 chars")
    if hook.get("type") and hook["type"] not in HOOK_TYPES:
        errs.append(f"invalid hook.type {hook['type']}")
    cta = b.get("cta", {})
    if cta.get("type") and cta["type"] not in CTA_TYPES:
        errs.append(f"invalid cta.type {cta['type']}")
    if len(b.get("cover", {}).get("text", "")) > 40:
        errs.append("cover.text longer than 40 chars")
    return errs, warns


def cmd_validate(a):
    brief = load(a.brief)
    brief = brief.get("performance_brief", brief)
    ledger = load(a.ledger) if a.ledger else None
    errs, warns = validate_brief(brief, ledger, a.brand)
    print(json.dumps({"ok": not errs, "errors": errs, "warnings": warns}, indent=2, ensure_ascii=False))
    return 1 if errs else 0


def cmd_diagnose(a):
    ledger = load(a.ledger)
    piece = next((p for p in ledger.get("pieces", []) if p["piece_id"] == a.piece), None)
    if piece is None:
        print(json.dumps({"error": f"piece {a.piece} not in ledger"}))
        return 2
    cl = piece.get("content_line") if a.cohort == "content_line" else None
    peers = [p for p in pieces_for(ledger, piece["brand"], cl) if p["piece_id"] != a.piece]
    st = cohort_stats(peers)
    m = piece["metrics"]
    findings = []
    if st["n"] == 0:
        findings.append({"stage": "insufficient_data", "detail": "no comparable pieces in the same brand/cohort"})
    else:
        sk, msk = m.get("skip_rate_3s_pct"), st["median_skip_rate_3s_pct"]
        wt, mwt = m.get("avg_watch_time_s"), st["median_avg_watch_time_s"]
        en, men = m.get("engagement_rate_pct"), st["median_engagement_rate_pct"]
        rc, mrc = m.get("reach"), st["median_reach"]
        if sk is not None and msk is not None and sk >= msk + SKIP_DELTA_PP:
            findings.append({"stage": "hook", "detail": f"skip rate 3s {sk}% vs cohort median {msk}%"})
        elif wt is not None and mwt is not None and wt < mwt:
            findings.append({"stage": "pacing_promise", "detail": f"avg watch time {wt}s vs cohort median {mwt}s"})
        if en is not None and men is not None and en < men:
            findings.append({"stage": "payoff_utility", "detail": f"engagement rate {en}% vs cohort median {men}"})
        if rc is not None and mrc is not None and rc < mrc and not findings:
            findings.append({"stage": "distribution", "detail": f"reach {rc} vs cohort median {mrc}; ratios at/above median"})
        if not findings:
            findings.append({"stage": "none", "detail": "at or above cohort median on all available metrics"})
    print(json.dumps({"piece_id": a.piece, "brand": piece["brand"], "cohort": a.cohort,
                      "cohort_stats_excluding_piece": st, "findings": findings,
                      "evidence": st.get("evidence", "directional")}, indent=2, ensure_ascii=False))
    return 0


# --- Closed loop: ingestion -------------------------------------------------------------------
# Single source of truth per metric: each ledger metric maps to exactly one platform field.
METRIC_REGISTRY = {
    "instagram_reel": {
        "date": "IGRE01", "published_at": "IGRE02", "url": "IGRE06", "engagement_rate_pct": "IGRE08", "reach": "IGRE11",
        "saves": "IGRE12", "shares": "IGRE21", "comments": "IGRE07", "views": "IGRE23",
        "avg_watch_time_s": "IGRE24", "view_rate_3s_pct": "IGRE28", "skip_rate_3s_pct": "IGRE30",
    },
}


def _num(v):
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return None


def cmd_ingest(a):
    """Append a Metricool read to the ledger. Never overwrites earlier reads; idempotent per (piece, read_at)."""
    ledger = load(a.ledger)
    rows = load(a.rows)
    fields = a.fields.split(",")
    reg = METRIC_REGISTRY[a.kind]
    inv = {fid: name for name, fid in reg.items()}
    unknown = [f for f in fields if f not in inv]
    if unknown:
        print(json.dumps({"error": f"fields not in registry for {a.kind}: {unknown}"}))
        return 2
    rows = rows.get("rows", rows)
    by_url = {p.get("url"): p for p in ledger.setdefault("pieces", [])}
    added, appended, skipped = 0, 0, 0
    for row in rows:
        rec = dict(zip(fields, row))
        url = rec.get(reg["url"])
        if not url:
            continue
        metrics = {inv[f]: _num(v) for f, v in rec.items() if inv[f] not in ("date", "published_at", "url")}
        piece = by_url.get(url)
        if piece is None:
            if not a.brand:
                print(json.dumps({"error": "new piece needs --brand (brand isolation)"}))
                return 2
            d = str(rec.get(reg["date"]) or rec.get(reg["published_at"]) or "")[:8]
            piece = {"piece_id": f"ig-{d}-{url.rstrip('/').split('/')[-1]}", "brand": a.brand,
                     "content_line": "unclassified", "content_line_source": "pending_review",
                     "network": "instagram", "format": "reel",
                     "published": f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 else None,
                     "url": url, "metrics": {}, "reads": [], "hypotheses_tested": []}
            ledger["pieces"].append(piece)
            by_url[url] = piece
            added += 1
        elif a.brand and piece.get("brand") != a.brand:
            skipped += 1  # never write another brand's record
            continue
        if rec.get(reg["published_at"]):
            s = str(rec[reg["published_at"]])
            piece["published_at"] = f"{s[:4]}-{s[4:6]}-{s[6:8]}T{s[8:10]}:{s[10:12]}" if len(s) >= 12 else s
        reads = piece.setdefault("reads", [])
        if any(r.get("read_at") == a.read_at for r in reads):
            skipped += 1
            continue
        reads.append({"read_at": a.read_at, "source": a.source, "metrics": metrics})
        piece["metrics"].update({k: v for k, v in metrics.items() if v is not None})
        piece["metrics_source"] = f"{a.source}, read {a.read_at}"
        appended += 1
    ledger["metric_registry"] = METRIC_REGISTRY
    with open(a.ledger, "w", encoding="utf-8") as fh:
        json.dump(ledger, fh, ensure_ascii=False, indent=2)
    print(json.dumps({"added": added, "reads_appended": appended, "skipped": skipped,
                      "pieces_pending_classification": [p["piece_id"] for p in ledger["pieces"]
                                                         if p.get("content_line") == "unclassified"]}, indent=2))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("baseline"); b.add_argument("--ledger", required=True); b.add_argument("--brand", required=True); b.add_argument("--content-line")
    v = sub.add_parser("validate"); v.add_argument("brief"); v.add_argument("--ledger"); v.add_argument("--brand")
    d = sub.add_parser("diagnose"); d.add_argument("--ledger", required=True); d.add_argument("--piece", required=True)
    d.add_argument("--cohort", choices=["content_line", "brand"], default="content_line")
    g = sub.add_parser("ingest"); g.add_argument("--ledger", required=True); g.add_argument("--rows", required=True)
    g.add_argument("--fields", required=True, help="comma-separated Metricool field IDs, in row order")
    g.add_argument("--kind", default="instagram_reel", choices=sorted(METRIC_REGISTRY))
    g.add_argument("--brand"); g.add_argument("--read-at", dest="read_at", required=True)
    g.add_argument("--source", default="metricool")
    a = ap.parse_args(argv)
    try:
        return {"baseline": cmd_baseline, "validate": cmd_validate, "diagnose": cmd_diagnose, "ingest": cmd_ingest}[a.cmd](a)
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
