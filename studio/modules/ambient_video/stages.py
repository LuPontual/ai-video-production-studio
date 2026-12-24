"""The production stages. Each takes a `Ctx` and returns a result dict:

    {"status": "done" | "skipped" | "waiting_approval" | "blocked", "outputs": {name: Path}, ...report fields}

A stage raises on a technical failure (the runner records it and stops). "blocked"/"waiting_approval" are not
failures: they are gates that only a person can open.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import ENGINE_VERSION, ff, youtube
from .job import Job
from .ledger import EventLog, ProductionLedger, atomic_write_json, sha256_file

BANNED_CLAIMS = [r"\bcures?\b", r"\bguarantee", r"\btreats? insomnia\b", r"\bcura\b", r"\bgarantid", r"\bmedical\b"]


class StageFailed(RuntimeError):
    pass


@dataclass
class Ctx:
    job: Job
    work: Path
    log: EventLog
    store: object
    ledger: ProductionLedger
    approvals_path: Path
    options: dict = field(default_factory=dict)
    artifacts: dict = field(default_factory=dict)  # name -> Path, filled as stages run

    def d(self, sub: str) -> Path:
        p = self.work / sub
        p.mkdir(parents=True, exist_ok=True)
        return p

    def visual_source(self) -> Path:
        return self.artifacts.get("remotion_loop") or self.job.resolve(self.job["visual"]["source"])


def _write(ctx: Ctx, sub: str, name: str, data) -> Path:
    p = ctx.d(sub) / name
    atomic_write_json(p, data)
    return p


# ------------------------------------------------------------------------------------------- 1 intake
def intake(ctx: Ctx) -> dict:
    job = ctx.job
    errs = job.validate(verify_hashes=True)
    if errs:
        _write(ctx, "intake", "intake-report.json", {"result": "fail", "errors": errs})
        raise StageFailed("intake failed:\n- " + "\n- ".join(errs))
    assets = []
    for a in job.assets():
        info = ff.probe(job.resolve(a["path"]))
        assets.append({"role": a["role"], "path": a["path"], "sha256": a["sha256"],
                       "duration_s": float(info["format"].get("duration", 0) or 0),
                       "streams": [s.get("codec_type") + ":" + s.get("codec_name", "?") for s in info["streams"]]})
    ctx.ledger.claim(job["slot_date"], job.content_key(), job.job_id)
    rep = {"result": "pass", "job_id": job.job_id, "slot_date": job["slot_date"], "content_key": job.content_key(),
           "brief": job["brief"], "target": job.target, "assets": assets, "engine": ENGINE_VERSION, "tools": ff.versions()}
    return {"status": "done", "outputs": {"intake_report": _write(ctx, "intake", "intake-report.json", rep)}}


# ------------------------------------------------------------------------------------------- 6 remotion (optional)
def remotion(ctx: Ctx) -> dict:
    """Render the base loop with the existing Remotion project when the job asks for it (e.g. CozyNightLoop).
    Requires the Node dependencies already installed in motion/ (approval gate 1); otherwise it fails loudly."""
    spec = ctx.job["visual"].get("remotion")
    if not spec:
        return {"status": "skipped", "reason": "job does not request a Remotion composition", "outputs": {}}
    repo = Path(__file__).resolve().parents[3]
    render = repo / "motion" / "scripts" / "render.mjs"
    if not (repo / "motion" / "node_modules").exists():
        raise StageFailed("Remotion requested but motion/node_modules is missing (npm ci needs approval on this runner)")
    out = ctx.d("remotion") / "loop.mp4"
    props = _write(ctx, "remotion", "props.json", spec["props"])
    ff.run(["node", str(render), "--composition", spec["composition"], "--props", str(props), "--out", str(out)], timeout=3600)
    ctx.artifacts["remotion_loop"] = out
    return {"status": "done", "outputs": {"remotion_loop": out, "remotion_props": props}}


# ------------------------------------------------------------------------------------------- 2 brand / direction
def brand(ctx: Ctx) -> dict:
    job, t = ctx.job, ctx.job.target
    v = job["visual"]
    info = ff.probe(ctx.visual_source())
    vs = ff.stream(info, "video")
    if not vs:
        raise StageFailed("visual source has no video stream")
    checks, fails = [], []

    def chk(name, ok, detail, blocking=True):
        checks.append({"check": name, "status": "pass" if ok else ("fail" if blocking else "warn"), "detail": detail})
        if not ok and blocking:
            fails.append(f"{name}: {detail}")

    w, h, fps = vs["width"], vs["height"], ff.fps_of(vs)
    native = (w, h) == (t["width"], t["height"])
    upscale_ok = bool(v.get("upscale_approved"))
    chk("resolution_native", native or upscale_ok,
        f"{w}x{h} vs target {t['width']}x{t['height']}" + ("" if native else (" — upscale APPROVED, will be labelled" if upscale_ok else " — below/above target and no approved upscale")))
    chk("aspect_16x9", abs(w / h - 16 / 9) < 0.01, f"{w / h:.4f}")
    chk("frame_rate", abs(fps - t["fps"]) < 0.01 or bool(v.get("fps_conform_approved")), f"{fps:.3f} fps vs {t['fps']}")
    if v["mode"] == "loop":
        dur = float(info["format"]["duration"])
        chk("loop_length", 5 <= dur <= 900, f"{dur:.2f}s (5–900 s)")
        chk("no_audio_in_visual_loop", ff.stream(info, "audio") is None or bool(v.get("ignore_embedded_audio")),
            "brand manual: master visual clip carries no audio (audio is built separately)")
    if job["brief"].get("rain") and not job["brief"].get("rain_approved"):
        chk("rain_requires_specific_approval", False, "strategic plan: rain scenes need their own approval")
    # Creative rules a machine cannot judge reliably → mandatory human checklist in the approval queue.
    creative = ["Night is unmistakable; sky near black", "No text, logo or watermark on the plate",
                "No artificial stars or added particles", "Camera locked; only slow, localized motion",
                "No people or screens", "Music and ambience enter softly, no jumps"]
    rep = {"result": "fail" if fails else "pass", "checks": checks, "creative_checklist": creative,
           "native_resolution_verifier": _native_verifier(ctx.visual_source())}
    p = _write(ctx, "brand", "brand-report.json", rep)
    if fails:
        raise StageFailed("brand/visual direction failed:\n- " + "\n- ".join(fails))
    return {"status": "done", "outputs": {"brand_report": p}}


def _native_verifier(path: Path) -> dict:
    try:  # existing Visual Intelligence verifier (needs numpy/Pillow/scipy, not installed on a bare runner)
        from studio.visual.verify_resolution import verify  # type: ignore
        return {"ran": True, "result": verify(str(path))}
    except Exception as e:  # noqa: BLE001
        return {"ran": False, "reason": f"{type(e).__name__}: {e}"[:200]}


# ------------------------------------------------------------------------------------------- 3 ingestion
def ingest(ctx: Ctx) -> dict:
    job, t = ctx.job, ctx.job.target
    v = job["visual"]
    src = ctx.visual_source()
    out = ctx.d("ingest")
    if v["mode"] == "existing_master":
        info = ff.probe(src)
        rep = {"mode": "existing_master", "source": str(src), "duration_s": float(info["format"]["duration"]),
               "note": "existing master is referenced read-only; no re-render"}
        return {"status": "done", "outputs": {"ingest_report": _write(ctx, "ingest", "ingest-report.json", rep)}}
    # Closed GOPs and no B-frames: decode order == display order, so the stream-copy cut at the target duration is
    # frame-exact and every repetition starts on an IDR frame.
    gop = int(round(t["fps"] * 2))
    mezz = out / "loop.mp4"
    vf = [f"scale={t['width']}:{t['height']}:flags=lanczos", f"fps={t['fps']}", "format=yuv420p"]
    ff.ffmpeg("-i", str(src), "-an", "-vf", ",".join(vf), "-c:v", "libx264", "-preset", ctx.options.get("x264_preset", "medium"),
              "-crf", str(t.get("crf", 20)), "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0", "-bf", "0",
              "-x264-params", "open-gop=0", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
              "-video_track_timescale", "90000", "-movflags", "+faststart", str(mezz))
    info = ff.probe(mezz)
    vs = ff.stream(info, "video")
    rep = {"mode": "loop", "source": job["visual"]["source"], "mezzanine": "ingest/loop.mp4",
           "duration_s": float(info["format"]["duration"]), "frames": ff.count_frames(mezz),
           "bit_rate": int(info["format"].get("bit_rate", 0)), "width": vs["width"], "height": vs["height"],
           "upscaled": (ff.stream(ff.probe(src), "video")["width"], ff.stream(ff.probe(src), "video")["height"]) != (t["width"], t["height"])}
    ctx.artifacts["mezz_loop"] = mezz
    return {"status": "done", "outputs": {"mezz_loop": mezz, "ingest_report": _write(ctx, "ingest", "ingest-report.json", rep)}}


# ------------------------------------------------------------------------------------------- 4 loop verification
def loop_verify(ctx: Ctx) -> dict:
    """Last-to-first transition check by motion extrapolation.

    For every sampled triple of consecutive frames (a, b, c) we predict c ≈ 2b − a and measure the prediction error.
    Smooth motion — the only kind the brand allows — predicts well everywhere, so the error across the seam
    (… last-1, last → first … and last, first → second) must be no worse than the clip's own interior errors.
    A jump or a reset at the seam breaks the prediction; a duplicated frame at the seam is flagged as a hold."""
    if ctx.job["visual"]["mode"] != "loop":
        return {"status": "skipped", "reason": "existing master: continuity is checked in QA", "outputs": {}}
    mezz = ctx.work / "ingest" / "loop.mp4"
    w, h = int(ctx.options.get("loop_analysis_w", 320)), int(ctx.options.get("loop_analysis_h", 180))
    n = ff.count_frames(mezz)
    stride = max(1, (n - 2) // int(ctx.options.get("loop_samples", 300)))
    want = set(range(0, n - 2, stride))
    need = {i + d for i in want for d in (0, 1, 2)} | {0, 1, n - 2, n - 1}
    frames = {}
    proc = ff.subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(mezz), "-vf", f"scale={w}:{h}:flags=area,format=gray",
                                "-f", "rawvideo", "-"], stdout=ff.subprocess.PIPE)
    i = 0
    while True:
        buf = proc.stdout.read(w * h)
        if len(buf) < w * h:
            break
        if i in need:
            frames[i] = buf
        i += 1
    proc.wait()
    n = i
    interior = [_extrap(frames[k], frames[k + 1], frames[k + 2], w, h) for k in sorted(want) if k + 2 < n - 0 and k + 2 in frames]
    seam_a = _extrap(frames[n - 2], frames[n - 1], frames[0], w, h)
    seam_b = _extrap(frames[n - 1], frames[0], frames[1], w, h)
    hold = _mad(frames[n - 1], frames[0])
    srt = sorted(interior)
    p99 = srt[int(0.99 * (len(srt) - 1))] if srt else 0.0
    med = srt[len(srt) // 2] if srt else 0.0
    ratio = float(ctx.options.get("seam_ratio_max", 1.5))
    limit = ratio * p99 + 0.05
    seam = max(seam_a, seam_b)
    moving = _mad(frames[0], frames[1]) > 0 or med > 0
    if p99 == 0 and seam == 0:
        ok, reason = True, "static plate: no motion anywhere"
    elif hold == 0 and moving:
        ok, reason = False, "frozen seam: last frame equals first while the clip moves → a hold every loop (trim the last frame)"
    else:
        ok = seam <= limit
        reason = f"seam extrapolation error {seam:.3f} vs interior p99 {p99:.3f} / median {med:.3f} (limit {limit:.3f})"
    e = ff.ffmpeg("-i", str(mezz), "-vf", "blackdetect=d=0.5:pix_th=0.05", "-an", "-f", "null", "-").stderr
    blacks = re.findall(r"black_start:([\d.]+)", e)
    rep = {"frames": n, "analysis": f"{w}x{h} grey; error = worst 20×20 block of mean |c − (2b − a)| (0–255)", "samples": len(interior),
           "seam_error": [round(seam_a, 4), round(seam_b, 4)], "interior_p99": round(p99, 4), "interior_median": round(med, 4),
           "limit": round(limit, 4), "black_segments": blacks, "pass": bool(ok and not blacks),
           "reason": reason + (f"; black segments at {blacks}" if blacks else "")}
    p = _write(ctx, "loop", "loop-report.json", rep)
    if not rep["pass"]:
        raise StageFailed("loop verification failed: " + rep["reason"])
    return {"status": "done", "outputs": {"loop_report": p}}


def _extrap(a: bytes, b: bytes, c: bytes, w: int = 320, h: int = 180, block: int = 20) -> float:
    """Worst block of the extrapolation error: a jump is local (one object moves), so a frame-wide mean would hide it."""
    try:
        import numpy as np  # optional speed-up; the pure-Python fallback returns the same value
        A, B, C = (np.frombuffer(x, np.uint8).astype(np.int16).reshape(h, w) for x in (a, b, c))
        e = np.abs(C - np.clip(2 * B - A, 0, 255)).astype(np.float64)
        hb, wb = h // block, w // block
        e = e[:hb * block, :wb * block].reshape(hb, block, wb, block).mean(axis=(1, 3))
        return float(e.max())
    except ImportError:
        worst = 0.0
        for by in range(0, h - block + 1, block):
            for bx in range(0, w - block + 1, block):
                tot = 0
                for y in range(by, by + block):
                    o = y * w
                    for x in range(o + bx, o + bx + block):
                        tot += abs(c[x] - min(255, max(0, 2 * b[x] - a[x])))
                worst = max(worst, tot / (block * block))
        return worst


def _mad(a: bytes, b: bytes) -> float:
    try:
        import numpy as np
        return float(np.mean(np.abs(np.frombuffer(a, np.uint8).astype(np.int16) - np.frombuffer(b, np.uint8))))
    except ImportError:
        return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


# ------------------------------------------------------------------------------------------- 5 long-form assembly
def assemble(ctx: Ctx) -> dict:
    job, t = ctx.job, ctx.job.target
    D = float(t["duration_s"])
    out = ctx.d("assembly")
    a = job["audio"]
    v = job["visual"]
    if v["mode"] == "existing_master" and not a.get("tracks"):
        master = out / "master.mp4"
        ff.ffmpeg("-i", str(job.resolve(v["source"])), "-map", "0", "-c", "copy", "-t", f"{D:.3f}", str(master))
        return {"status": "done", "outputs": {"master": master}, "mode": "existing_master_copy"}

    # video: stream-copy repeats of the verified loop (no re-encode of 3h33); muxed straight into the master below,
    # so the runner disk never holds a second full-length video copy
    if v["mode"] == "loop":
        mezz = ctx.work / "ingest" / "loop.mp4"
        loop_s = float(ff.probe(mezz)["format"]["duration"])
        reps = math.ceil(D / loop_s)
        lst = out / "concat.txt"
        lst.write_text("".join(f"file '{mezz.as_posix()}'\n" for _ in range(reps)))
        vin = ["-f", "concat", "-safe", "0", "-i", str(lst)]
        est = mezz.stat().st_size / loop_s * D
    else:
        vin = ["-i", str(job.resolve(v["source"]))]
        reps, loop_s = 1, D
        est = job.resolve(v["source"]).stat().st_size
    free = shutil.disk_usage(out).free
    need = est * 1.15 + D * 192_000 / 8 * 1.1
    if free < need:
        raise StageFailed(f"not enough disk on this runner: need ~{need / 1e9:.1f} GB, free {free / 1e9:.1f} GB")

    # audio: seeded playlist with crossfades + looped ambience, two-pass loudness normalisation
    cf = float(a.get("crossfade_s", 6))
    fi, fo = float(a.get("fade_in_s", 8)), float(a.get("fade_out_s", 15))
    tracks = [job.resolve(x["path"]) for x in a["tracks"]]
    durs = [float(ff.probe(p)["format"]["duration"]) for p in tracks]
    if any(d_ <= 2 * cf for d_ in durs):
        raise StageFailed(f"every track must be longer than 2× crossfade ({cf}s): {durs}")
    order = job.playlist(durs, D, cf)
    # level-match every track to the target before crossfading, so track changes never jump in loudness
    gains = [float(t["loudness_lufs"]) - integrated_lufs(p) for p in tracks]
    args, chains = [], []
    for k, idx in enumerate(order):
        args += ["-i", str(tracks[idx])]
        chains.append(f"[{k}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={gains[idx]:.2f}dB[m{k}]")
    cur = "m0"
    for k in range(1, len(order)):
        chains.append(f"[{cur}][m{k}]acrossfade=d={cf}:c1=tri:c2=tri[x{k}]")
        cur = f"x{k}"
    mix_inputs = [f"[{cur}]"]
    for j, amb in enumerate(a.get("ambience", [])):
        idx = len(order) + j
        args += ["-stream_loop", "-1", "-i", str(job.resolve(amb["path"]))]
        chains.append(f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={float(amb.get('gain_db', -12))}dB[b{j}]")
        mix_inputs.append(f"[b{j}]")
    if len(mix_inputs) > 1:
        chains.append(f"{''.join(mix_inputs)}amix=inputs={len(mix_inputs)}:duration=first:normalize=0[mx]")
        cur = "mx"
    chains.append(f"[{cur}]atrim=0:{D:.3f},asetpts=N/SR/TB,afade=t=in:d={fi},afade=t=out:st={D - fo:.3f}:d={fo}[bed]")
    base = ";".join(chains)
    I, TP = float(t["loudness_lufs"]), float(t["true_peak_max_dbtp"]) - 0.5
    audio = out / "audio.m4a"
    mode = ctx.options.get("audio_norm", a.get("normalization", "single_pass"))
    if mode == "loudnorm_two_pass":  # exact but ~2× slower on 3h33 (loudnorm resamples to 192 kHz internally)
        e = ff.ffmpeg(*args, "-filter_complex", base + f";[bed]loudnorm=I={I}:TP={TP}:LRA=11:print_format=json[o]",
                      "-map", "[o]", "-f", "null", "-").stderr
        m = json.loads(e[e.rfind("{"): e.rfind("}") + 1])
        post = (f"loudnorm=I={I}:TP={TP}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
                f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
                f"aresample={t['audio_rate']}")
    else:  # tracks are already level-matched to the target; QA verifies loudness and true peak afterwards
        # Limiting at 4× oversampling catches inter-sample peaks (a 48 kHz limiter let a 3h33 bed reach 0.0 dBTP);
        # the extra 1 dB of ceiling margin absorbs AAC encoder overshoot.
        m = {"mode": "single_pass", "per_track_level_match": True, "limiter": "4x oversampled"}
        lim = 10 ** ((TP - 1.0) / 20)
        post = (f"aresample=192000,alimiter=limit={lim:.4f}:attack=5:release=200:level=disabled,"
                f"aresample={t['audio_rate']}")
    tp_max = float(t["true_peak_max_dbtp"])
    trim_db, measured = 0.0, []
    for _ in range(3):  # encode → measure the ENCODED true peak → trim gain only if needed (bounded)
        gain = f"volume={trim_db:.2f}dB," if trim_db else ""
        ff.ffmpeg(*args, "-filter_complex", base + f";[bed]{gain}{post}[o]", "-map", "[o]",
                  "-c:a", "aac", "-b:a", t["audio_bitrate"], "-ar", str(t["audio_rate"]), str(audio))
        tp_now, i_now = true_peak_and_lufs(audio)
        measured.append({"trim_db": trim_db, "true_peak_dbtp": tp_now, "integrated_lufs": i_now})
        if tp_now <= tp_max - 0.2:
            break
        trim_db -= tp_now - (tp_max - 0.4)
        if abs((i_now + trim_db) - float(t["loudness_lufs"])) > float(t["loudness_tol_lu"]):
            raise StageFailed(f"audio crest factor too high: true peak {tp_now} dBTP at {i_now} LUFS cannot meet "
                              f"≤{tp_max} dBTP and {t['loudness_lufs']}±{t['loudness_tol_lu']} LUFS together; "
                              "use audio.normalization=loudnorm_two_pass or a lower loudness target")
    else:
        raise StageFailed(f"true peak still above {tp_max} dBTP after corrections: {measured}")
    m["encoded_checks"] = measured
    master = out / "master.mp4"
    ff.ffmpeg(*vin, "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-t", f"{D:.3f}", str(master))
    plist = _write(ctx, "assembly", "playlist.json", {"order": [job["audio"]["tracks"][i]["path"] for i in order],
                                                      "track_gain_db": [round(g, 2) for g in gains],
                                                      "order_seed": job.order_seed(), "crossfade_s": cf,
                                                      "normalization": m, "video_repeats": reps, "loop_s": loop_s})
    return {"status": "done", "outputs": {"master": master, "audio_bed": audio, "playlist": plist}}


def true_peak_and_lufs(path: Path) -> tuple[float, float]:
    e = ff.ffmpeg("-i", str(path), "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-").stderr
    summ = e[e.rfind("Summary:"):]
    return (float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ).group(1)), float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1)))


def integrated_lufs(path: Path) -> float:
    e = ff.ffmpeg("-i", str(path), "-map", "0:a:0", "-af", "ebur128", "-f", "null", "-").stderr
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", e[e.rfind("Summary:"):]).group(1))


# ------------------------------------------------------------------------------------------- 7 audio + continuity QA
def qa(ctx: Ctx) -> dict:
    t = ctx.job.target
    D, fps = float(t["duration_s"]), float(t["fps"])
    master = ctx.work / "assembly" / "master.mp4"
    info = ff.probe(master)
    vs, au = ff.stream(info, "video"), ff.stream(info, "audio")
    R, fails = [], []

    def chk(name, ok, detail, blocking=True):
        R.append({"check": name, "status": "pass" if ok else ("fail" if blocking else "warn"), "detail": detail})
        if not ok and blocking:
            fails.append(f"{name}: {detail}")

    dur = float(info["format"]["duration"])
    chk("container_duration", abs(dur - D) <= 1.0 / fps + 0.1, f"{dur:.3f}s (target {D}s)")
    chk("video_codec", vs["codec_name"] == "h264" and vs.get("pix_fmt") == "yuv420p", f"{vs['codec_name']} {vs.get('pix_fmt')}")
    chk("resolution", (vs["width"], vs["height"]) == (t["width"], t["height"]), f"{vs['width']}x{vs['height']}")
    chk("frame_rate", abs(ff.fps_of(vs) - fps) < 0.01, f"{ff.fps_of(vs):.3f}")
    chk("audio_present", au is not None, au["codec_name"] if au else "none")
    # timestamp continuity across every loop join (packet-level, no decode)
    p = ff.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=dts_time", "-of", "csv=p=0", str(master)])
    ts = [float(x) for x in p.stdout.split() if x and x != "N/A"]
    gaps = [b - a_ for a_, b in zip(ts, ts[1:])]
    max_gap = max(gaps) if gaps else 0
    chk("video_timestamps_continuous", gaps and min(gaps) > 0 and max_gap <= 1.5 / fps, f"{len(ts)} packets, max step {max_gap:.4f}s, min step {min(gaps) if gaps else 0:.4f}s")
    expected = round(D * fps)
    chk("frame_count", abs(len(ts) - expected) <= 1, f"{len(ts)} (expected {expected})")
    if au:
        ad, vd = float(au.get("duration", dur)), float(vs.get("duration", dur))
        chk("av_duration_sync", abs(ad - vd) <= 1.0 / fps + 0.05, f"video {vd:.3f}s / audio {ad:.3f}s")
        e = ff.ffmpeg("-i", str(master), "-map", "0:a:0", "-vn", "-af", "ebur128=peak=true,silencedetect=n=-60dB:d=3", "-f", "null", "-").stderr
        summ = e[e.rfind("Summary:"):]
        I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summ).group(1))
        TPk = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ).group(1))
        chk("integrated_loudness", abs(I - t["loudness_lufs"]) <= t["loudness_tol_lu"], f"{I} LUFS (target {t['loudness_lufs']} ±{t['loudness_tol_lu']})")
        chk("true_peak", TPk <= t["true_peak_max_dbtp"], f"{TPk} dBTP (max {t['true_peak_max_dbtp']})")
        a = ctx.job["audio"]
        fi, fo = float(a.get("fade_in_s", 8)), float(a.get("fade_out_s", 15))
        S = {}
        for mt, ms in re.findall(r"t:\s*([\d.]+)\s+TARGET:.*?S:\s*(-?[\d.]+)", e):
            S[round(float(mt))] = float(ms)
        win = [k for k in sorted(S) if fi + 3 <= k <= D - fo - 3]
        jump_limit = float(ctx.options.get("max_short_term_jump_lu", 6.0))
        worst = max((abs(S[k + 3] - S[k]), k) for k in win if k + 3 in S) if len(win) > 3 else (0.0, 0)
        chk("no_loudness_jumps", worst[0] <= jump_limit, f"largest 3 s short-term change {worst[0]:.2f} LU at {worst[1]} s (limit {jump_limit})")
        sil = [(float(s), ) for s in re.findall(r"silence_start: (-?[\d.]+)", e)]
        inner = [s[0] for s in sil if fi < s[0] < D - fo]
        chk("no_dropouts", not inner, f"silences ≥3 s below −60 dBFS outside fades: {inner[:5]}" if inner else "none")
    # short review preview for the human approval queue: start, first loop join, end
    loop_s = float(ff.probe(ctx.work / "ingest" / "loop.mp4")["format"]["duration"]) if (ctx.work / "ingest" / "loop.mp4").exists() else 60.0
    seg = float(ctx.options.get("preview_segment_s", 20))
    starts = [0.0, max(0.0, loop_s - seg / 2), max(0.0, D - seg)]
    args, fc = [], []
    for i, s in enumerate(starts):
        args += ["-ss", f"{s:.3f}", "-t", f"{seg:.3f}", "-i", str(master)]
        fc.append(f"[{i}:v]scale=1280:720,setsar=1,fps={fps}[v{i}];[{i}:a]aresample=48000[a{i}]")
    fc.append("".join(f"[v{i}][a{i}]" for i in range(3)) + "concat=n=3:v=1:a=1[v][a]")
    prev = ctx.d("qa") / "review-preview.mp4"
    ff.ffmpeg(*args, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
              "-crf", "28", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(prev))
    rep = {"result": "fail" if fails else "pass", "checks": R, "preview": "qa/review-preview.mp4", "preview_starts_s": starts,
           "note": "black/freeze detection runs on the verified loop (stage 4); the master repeats it by stream copy"}
    p = _write(ctx, "qa", "qa-report.json", rep)
    if fails:
        raise StageFailed("QA failed:\n- " + "\n- ".join(fails))
    return {"status": "done", "outputs": {"qa_report": p, "review_preview": prev}}


# ------------------------------------------------------------------------------------------- 8 thumbnail + metadata
def delivery(ctx: Ctx) -> dict:
    meta = dict(ctx.job["metadata"])
    master = ctx.work / "assembly" / "master.mp4"
    errs = []
    title, desc, tags = meta.get("title", ""), meta.get("description", ""), meta.get("tags", [])
    if not title or len(title) > 100:
        errs.append(f"title must be 1–100 characters (has {len(title)})")
    for fld, val in (("title", title), ("description", desc)):
        if "<" in val or ">" in val:
            errs.append(f"{fld} contains '<' or '>' (rejected by YouTube)")
    if len(desc.encode()) > 5000:
        errs.append("description exceeds 5,000 bytes")
    if sum(len(x) + (2 if " " in x else 0) for x in tags) + max(0, len(tags) - 1) > 500:
        errs.append("tags exceed 500 characters")
    text = " ".join([title, desc, *tags]).lower()
    for pat in BANNED_CLAIMS:
        if re.search(pat, text):
            errs.append(f"health/guarantee claim not allowed (strategic plan): /{pat}/")
    if "contains_synthetic_media" not in meta:
        errs.append("metadata.contains_synthetic_media must be stated explicitly (YouTube altered/synthetic disclosure)")
    thumb = ctx.d("delivery") / "thumbnail.jpg"
    ff.ffmpeg("-ss", str(float(meta.get("thumbnail_time_s", 30))), "-i", str(master), "-frames:v", "1",
              "-vf", "scale=1280:720:flags=lanczos", "-q:v", "3", str(thumb))
    size = thumb.stat().st_size
    if size > 2 * 1024 * 1024:
        errs.append(f"thumbnail {size} bytes exceeds YouTube's 2 MB limit")
    body = youtube.request_body(meta)
    p = _write(ctx, "delivery", "youtube-metadata.json", {"request_body": body, "thumbnail": "delivery/thumbnail.jpg",
                                                          "thumbnail_bytes": size, "validation_errors": errs,
                                                          "note": "thumbnail is a frame grab for review; a designed thumbnail needs creative approval"})
    if errs:
        raise StageFailed("metadata/thumbnail invalid:\n- " + "\n- ".join(errs))
    return {"status": "done", "outputs": {"thumbnail": thumb, "youtube_metadata": p}}


# ------------------------------------------------------------------------------------------- 9 rights record
def rights(ctx: Ctx) -> dict:
    recs = {r["id"]: r for r in ctx.job["rights"]}
    rows, cleared = [], True
    for a in ctx.job.assets():
        r = recs.get(a.get("rights_id"), {})
        ok = r.get("status") == "verified" and r.get("commercial_use") is True and bool(r.get("evidence")) and bool(r.get("verified_by"))
        cleared &= ok
        rows.append({"role": a["role"], "path": a["path"], "sha256": a.get("sha256"), "rights_id": a.get("rights_id"),
                     "owner": r.get("owner"), "license": r.get("license"), "commercial_use": r.get("commercial_use"),
                     "evidence": r.get("evidence"), "verified_by": r.get("verified_by"), "verified_at": r.get("verified_at"),
                     "status": r.get("status", "missing"), "cleared": ok})
    p = _write(ctx, "rights", "rights-record.json", {"cleared": cleared, "assets": rows,
                                                     "rule": "publish is blocked until every asset is verified, commercial use allowed, with evidence and a named verifier"})
    return {"status": "done" if cleared else "blocked", "outputs": {"rights_record": p}, "cleared": cleared}


# ------------------------------------------------------------------------------------------- 10 approval queue
def approval(ctx: Ctx) -> dict:
    master = ctx.work / "assembly" / "master.mp4"
    digest = sha256_file(master)
    ctx.artifacts["master_sha256"] = digest
    approvals = json.loads(ctx.approvals_path.read_text()) if ctx.approvals_path.exists() else []
    rights_rec = json.loads((ctx.work / "rights" / "rights-record.json").read_text())
    blockers = youtube.gate_check(approvals, digest, rights_rec["cleared"])
    brand_rep = json.loads((ctx.work / "brand" / "brand-report.json").read_text())
    req = {"job_id": ctx.job.job_id, "slot_date": ctx.job["slot_date"], "master_sha256": digest,
           "master_bytes": master.stat().st_size, "review_preview": "qa/review-preview.mp4", "thumbnail": "delivery/thumbnail.jpg",
           "metadata": "delivery/youtube-metadata.json", "qa_report": "qa/qa-report.json", "rights_record": "rights/rights-record.json",
           "creative_checklist": brand_rep["creative_checklist"], "gates_required": ["creative", "rights", "publish"],
           "how_to_approve": f"append {{\"gate\": \"creative|rights|publish\", \"approver\": \"<name>\", \"at\": \"<ISO time>\", "
                             f"\"master_sha256\": \"{digest}\"}} to approvals.json; any re-render changes the hash and voids old approvals",
           "open_blockers": blockers}
    p = _write(ctx, "approval", "approval-request.json", req)
    return {"status": "waiting_approval" if blockers else "done", "outputs": {"approval_request": p}, "blockers": blockers}


# ------------------------------------------------------------------------------------------- 11 private storage
def storage(ctx: Ctx) -> dict:
    digest = ctx.artifacts.get("master_sha256") or sha256_file(ctx.work / "assembly" / "master.mp4")
    prefix = f"{ctx.job['brand']}/{ctx.job.job_id}/{digest[:12]}"
    items = {"master.mp4": "assembly/master.mp4", "review-preview.mp4": "qa/review-preview.mp4", "thumbnail.jpg": "delivery/thumbnail.jpg",
             "youtube-metadata.json": "delivery/youtube-metadata.json", "approval-request.json": "approval/approval-request.json",
             "rights-record.json": "rights/rights-record.json", "qa-report.json": "qa/qa-report.json", "state.json": "state.json"}
    receipts = []
    for name, rel in items.items():
        src = ctx.work / rel
        if not src.exists():
            continue
        key = f"{prefix}/{name}"
        if name.endswith(".json"):  # records change between runs → content-addressed name, never an overwrite
            key = f"{prefix}/records/{name[:-5]}.{sha256_file(src)[:12]}.json"
        receipts.append(ctx.store.put(src, key))
    p = _write(ctx, "storage", "storage-receipt.json", {"store": getattr(ctx.store, "kind", "?"), "prefix": prefix, "items": receipts,
                                                        "public_links_created": 0})
    return {"status": "done", "outputs": {"storage_receipt": p}}


# ------------------------------------------------------------------------------------------- 12 YouTube publishing
def publish(ctx: Ctx) -> dict:
    master = ctx.work / "assembly" / "master.mp4"
    digest = ctx.artifacts.get("master_sha256") or sha256_file(master)
    approvals = json.loads(ctx.approvals_path.read_text()) if ctx.approvals_path.exists() else []
    rights_rec = json.loads((ctx.work / "rights" / "rights-record.json").read_text())
    meta = json.loads((ctx.work / "delivery" / "youtube-metadata.json").read_text())
    blockers = youtube.gate_check(approvals, digest, rights_rec["cleared"])
    prior = ctx.ledger.upload_for(digest)
    plan = {"master_sha256": digest, "bytes": master.stat().st_size, "request_body": meta["request_body"],
            "quota": "videos.insert = 1 unit in the Video Uploads bucket (100/day); thumbnails.set separate",
            "privacy": "private", "blockers": blockers, "already_uploaded": prior, "live_enabled": youtube.live_enabled()}
    p = _write(ctx, "publish", "publish-plan.json", plan)
    if prior:
        return {"status": "done", "outputs": {"publish_plan": p}, "video_id": prior.get("video_id"), "note": "duplicate prevented"}
    if blockers:
        return {"status": "blocked", "outputs": {"publish_plan": p}, "blockers": blockers}
    if not youtube.live_enabled():
        return {"status": "blocked", "outputs": {"publish_plan": p}, "blockers": ["dry run: YT_PUBLISH_ENABLED=1 and OAuth secrets not set"]}
    up = ctx.options.get("uploader") or youtube.YouTubeUploader()
    token = up.access_token()
    res = up.upload(master, meta["request_body"], token)
    vid = res.get("id")
    ctx.ledger.record_upload(digest, {"video_id": vid, "job_id": ctx.job.job_id, "privacy": "private"})
    try:
        up.set_thumbnail(vid, ctx.work / "delivery" / "thumbnail.jpg", token)
        thumb = "set"
    except Exception as e:  # noqa: BLE001 — thumbnail failure must not cause a re-upload
        thumb = f"failed: {e}"[:200]
    r = _write(ctx, "publish", "publish-result.json", {"video_id": vid, "privacy": "private", "thumbnail": thumb})
    return {"status": "done", "outputs": {"publish_plan": p, "publish_result": r}, "video_id": vid}


PIPELINE = [("intake", intake), ("remotion", remotion), ("brand", brand), ("ingest", ingest), ("loop_verify", loop_verify),
            ("assemble", assemble), ("qa", qa), ("delivery", delivery), ("rights", rights), ("approval", approval),
            ("storage", storage), ("publish", publish)]
