#!/usr/bin/env python3
"""Model-specific adapters: translate one model-agnostic visual brief into a validated request per image model.

DRY RUN ONLY. Nothing here calls a network API. Paid execution stays behind config/providers.yaml (enabled: false)
and the approval gates in CLAUDE.md §2.

  python3 -m studio.visual.adapters plan BRIEF.json [--model all|openai_gpt_image|gemini_nano_banana|runway_gen4_image] [--out plan.json]
  python3 -m studio.visual.adapters stale        # lists registry facts older than stale_after_days
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from fractions import Fraction

import jsonschema
import yaml

from . import ROOT

REGISTRY = ROOT / "config/visual/models.yaml"
SOURCES = ROOT / "docs/visual-intelligence/sources.yaml"
SCHEMA = ROOT / "schemas/visual-brief.schema.json"
GENERATIVE = ("openai_gpt_image", "gemini_nano_banana", "runway_gen4_image")


def load_registry() -> dict:
    return yaml.safe_load(REGISTRY.read_text())


def validate_brief(brief: dict) -> list[str]:
    v = jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text()))
    errs = [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in v.iter_errors(brief)]
    w, h = brief.get("output", {}).get("target_px", [0, 0])
    ar = brief.get("output", {}).get("aspect_ratio", "1:1")
    if w and h:
        a, b = map(int, ar.split(":"))
        if abs(w / h - a / b) > 0.01:
            errs.append(f"output: target_px {w}x{h} does not match aspect_ratio {ar}")
    return errs


# ---------------------------------------------------------------- prompt composition (universal standard → model dialect)
def _sections(brief: dict) -> list[tuple[str, str]]:
    keys = [("subject", "Subject"), ("setting", "Setting"), ("composition", "Composition"), ("lighting", "Lighting"),
            ("camera", "Camera"), ("style", "Style")]
    out = [(label, brief[k].strip()) for k, label in keys if brief.get(k)]
    if brief.get("palette"):
        out.append(("Palette", ", ".join(brief["palette"])))
    return out


def compose_prompt(brief: dict, model: str) -> str:
    secs = _sections(brief)
    text = brief.get("text_in_image") or []
    avoid = brief["constraints"]["avoid"]
    preserve = brief.get("preserve") or []
    refs = brief.get("references") or []
    if model == "runway_gen4_image":
        # Dense, comma-led description; references via @tag; ≤ 1,000 chars (validated in plan()).
        tags = " ".join(f"@{r['tag']}" for r in refs if r.get("tag"))
        body = ". ".join(v for _, v in secs)
        parts = [f"{tags} {body}".strip()]
        if text:
            parts.append("Text: " + "; ".join(f'"{t}"' for t in text))
        parts.append("Avoid: " + ", ".join(avoid))
        return ". ".join(parts)
    lines = []
    if model == "gemini_nano_banana" and brief.get("use_case") == "edit":
        lines.append("Edit the provided image. Change only what is described below.")
    for label, v in secs:
        lines.append(f"{label}: {v}")
    if text:
        lines.append("Render exactly this text, spelled as written, and no other text: " + " | ".join(f'"{t}"' for t in text))
    else:
        lines.append("No text, letters, numbers, logos or watermarks anywhere in the image.")
    if preserve:
        lines.append("Keep unchanged: " + "; ".join(preserve))
    if refs and model == "gemini_nano_banana":
        lines.append("Reference images: " + "; ".join(f"image {i + 1} = {r['role']}" for i, r in enumerate(refs)))
    lines.append("Do not include: " + "; ".join(avoid))
    return "\n".join(lines)


# ---------------------------------------------------------------- size resolution per model
def _ratio(ar: str) -> Fraction:
    a, b = map(int, ar.split(":"))
    return Fraction(a, b)


def _openai_size(cfg: dict, w: int, h: int) -> tuple[list[int], list[str]]:
    s, issues = cfg["size"], []
    m = s["multiple_of"]
    W, H = w, h
    scale = min(1.0, s["max_edge_px"] / max(W, H), math.sqrt(s["max_total_px"] / (W * H)))
    W, H = int(W * scale) // m * m, int(H * scale) // m * m
    if W * H < s["min_total_px"]:
        k = math.sqrt(s["min_total_px"] / (W * H))
        W, H = math.ceil(W * k / m) * m, math.ceil(H * k / m) * m
    if not (s["aspect_min"] <= W / H <= s["aspect_max"]):
        issues.append(f"aspect {W}x{H} outside 1:3..3:1")
    ex = s.get("experimental_above")
    if ex and W * H > ex[0] * ex[1]:
        issues.append(f"{W}x{H} is above {ex[0]}x{ex[1]}: experimental on GPT-Image-2.5 (verify on 2.6)")
    return [W, H], issues


def _gemini_size(cfg: dict, ar: str, w: int, h: int, variant: str) -> tuple[str | None, list[str]]:
    issues = []
    if ar not in cfg["aspect_ratios"]:
        issues.append(f"aspect_ratio {ar} not supported")
    sizes = cfg["model_ids"]["variants"][variant]["sizes"]
    mp = cfg["size"]["approx_megapixels"]
    need = w * h / 1e6
    for tok in ("1K", "2K", "4K"):
        if tok in sizes and mp[tok] * 0.95 >= need:
            return tok, issues
    issues.append(f"{variant} max size {sizes[-1]} (~{mp.get(sizes[-1], '?')} MP) < target {need:.1f} MP")
    return sizes[-1], issues


def _runway_size(cfg: dict, ar: str, w: int, h: int) -> tuple[list[int] | None, list[str]]:
    want = _ratio(ar)
    best = None
    for r in cfg["size"]["allowed"]:
        a, b = map(int, r.split(":"))
        if abs(a / b - float(want)) < 0.01 and (best is None or a * b > best[0] * best[1]):
            best = [a, b]
    return best, ([] if best else [f"no gen4_image ratio matches {ar}"])


def plan(brief: dict, model: str, reg: dict | None = None, variant: str | None = None) -> dict:
    reg = reg or load_registry()
    cfg = reg["models"][model]
    out = brief["output"]
    w, h = out["target_px"]
    ar = out["aspect_ratio"]
    errors, warnings = [], []
    prompt = compose_prompt(brief, model)
    request: dict = {}
    native = None
    if model == "openai_gpt_image":
        native, issues = _openai_size(cfg, w, h)
        warnings += issues
        request = {"endpoint": cfg["endpoint"], "model": cfg["model_ids"]["recommended"] or "<confirm via GET /v1/models>",
                   "prompt": prompt, "size": f"{native[0]}x{native[1]}", "quality": "high",
                   "output_format": out.get("format", "png"), "n": 1}
        if out.get("transparent_background"):
            if request["output_format"] == "jpeg":
                errors.append("transparent background requires png or webp")
            request["background"] = "transparent"
        if cfg["model_ids"]["recommended"] is None:
            warnings.append("model id unresolved in official docs (2.5 vs 2.6 naming) — confirm before first paid call")
    elif model == "gemini_nano_banana":
        variant = variant or cfg["model_ids"]["recommended"]
        if brief.get("text_in_image") and variant != "gemini-3-pro-image":
            warnings.append("text in image: docs position gemini-3-pro-image as strongest for text rendering")
        size_tok, issues = _gemini_size(cfg, ar, w, h, variant)
        (errors if any("not supported" in i for i in issues) else warnings).extend(issues)
        mp = cfg["size"]["approx_megapixels"].get(size_tok, 0)
        native = [round(math.sqrt(mp * 1e6 * w / h)), round(math.sqrt(mp * 1e6 * h / w))]  # estimate only
        warnings.append("Gemini does not publish exact pixel dimensions: verify the returned file with verify_resolution")
        n_refs = len(brief.get("references") or [])
        if n_refs > cfg["references"]["max_total"]:
            errors.append(f"{n_refs} references > max {cfg['references']['max_total']}")
        request = {"model": variant, "input": prompt,
                   "response_format": {"type": "image", "aspect_ratio": ar, "image_size": size_tok}}
    elif model == "runway_gen4_image":
        native, issues = _runway_size(cfg, ar, w, h)
        errors += issues
        if len(prompt) > cfg["prompt"]["max_chars"]:
            errors.append(f"prompt {len(prompt)} chars > {cfg['prompt']['max_chars']}")
        refs = brief.get("references") or []
        if len(refs) > cfg["references"]["max_total"]:
            errors.append(f"{len(refs)} references > max {cfg['references']['max_total']}")
        if any(not r.get("tag") for r in refs):
            errors.append("every Runway reference needs a tag used as @tag in the prompt")
        request = {"endpoint": cfg["endpoint"], "model": "gen4_image", "ratio": f"{native[0]}:{native[1]}" if native else None,
                   "promptText": prompt, "referenceImages": [{"uri": r["path"], "tag": r.get("tag")} for r in refs],
                   "estimated_credits": cfg["cost"]["credits_per_image"]}
    else:
        raise SystemExit(f"unknown model {model}")
    upscale = bool(native) and (native[0] < w * 0.98 or native[1] < h * 0.98)
    if upscale and out["native_required"]:
        errors.append(f"native {native[0]}x{native[1]} < target {w}x{h} and native_required=true")
    elif upscale:
        warnings.append(f"needs upscale {native[0]}x{native[1]} → {w}x{h}; deliverable must be labelled 'upscaled', not native")
    return {"model": model, "variant": variant, "status": "blocked" if errors else "ready_dry_run",
            "native_px": native, "native_px_exact": model != "gemini_nano_banana", "target_px": [w, h],
            "upscale_needed": upscale, "errors": errors, "warnings": warnings, "prompt_chars": len(prompt),
            "request": request, "execution": "disabled — paid call needs approval (CLAUDE.md §2)"}


def stale(reg: dict) -> list[str]:
    src = yaml.safe_load(SOURCES.read_text())["sources"]
    limit = dt.date.today() - dt.timedelta(days=reg["stale_after_days"])
    return [f"{s['id']} retrieved {s['retrieved_at']}" for s in src if dt.date.fromisoformat(str(s["retrieved_at"])) < limit]


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("brief"); p.add_argument("--model", default="all"); p.add_argument("--out")
    sub.add_parser("stale")
    a = ap.parse_args(argv)
    reg = load_registry()
    if a.cmd == "stale":
        s = stale(reg); print("\n".join(s) or "all sources fresh"); return 1 if s else 0
    brief = json.loads(open(a.brief, encoding="utf-8").read())
    errs = validate_brief(brief)
    if errs:
        print(json.dumps({"brief_valid": False, "errors": errs}, indent=2)); return 2
    models = GENERATIVE if a.model == "all" else (a.model,)
    res = {"brief": brief["id"], "brand": brief["brand"], "brief_valid": True, "plans": [plan(brief, m, reg) for m in models]}
    ready = [p["model"] for p in res["plans"] if p["status"] == "ready_dry_run" and not p["upscale_needed"]]
    res["recommended_native"] = ready
    txt = json.dumps(res, indent=2, ensure_ascii=False)
    if a.out:
        open(a.out, "w", encoding="utf-8").write(txt + "\n")
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main())
