"""Stage 13 — the runner: checkpointed execution, retries, failure recovery, logs and duplicate prevention."""
from __future__ import annotations

import json
import time
import traceback
from pathlib import Path

from . import ENGINE_VERSION, ff
from .job import Job
from .ledger import EventLog, JobState, ProductionLedger, RunLock, sha256_file, sha256_json
from .stages import PIPELINE, Ctx, StageFailed
from .storage import open_store

TRANSIENT = (ff.FFError, OSError, TimeoutError)


def code_fingerprint() -> str:
    """Hash of the engine's own source: changing the code invalidates checkpoints, so stale outputs never survive."""
    here = Path(__file__).parent
    return sha256_json({p.name: sha256_file(p) for p in sorted(here.glob("*.py"))})


def run(job_path: str, work: str, store: str, ledger_path: str | None = None, approvals: str | None = None,
        until: str | None = None, retries: int = 1, options: dict | None = None) -> dict:
    job = Job(job_path)
    work_p = Path(work).resolve()
    work_p.mkdir(parents=True, exist_ok=True)
    log = EventLog(work_p / "events.jsonl")
    ff.set_log_hook(lambda e: log.write(**e))
    st = store if hasattr(store, "put") else open_store(store)
    ledger = ProductionLedger(ledger_path or (work_p.parent / "production-ledger.json"))
    ctx = Ctx(job=job, work=work_p, log=log, store=st, ledger=ledger,
              approvals_path=Path(approvals) if approvals else work_p / "approval" / "approvals.json", options=options or {})
    code = code_fingerprint()
    summary = {"job_id": job.job_id, "engine": ENGINE_VERSION, "code": code[:12], "stages": []}
    try:
        return _run(job, work_p, log, ctx, summary, code, until, retries, options)
    finally:
        ff.set_log_hook(None)


def _run(job, work_p, log, ctx, summary, code, until, retries, options):
    with RunLock(work_p / ".lock"):
        state = JobState(work_p / "state.json")
        state.data["job_id"] = job.job_id
        log.write("run_start", job_id=job.job_id, engine=ENGINE_VERSION)
        upstream: dict = {}
        for name, fn in PIPELINE:
            appr = sha256_file(ctx.approvals_path) if ctx.approvals_path.exists() else None
            key = sha256_json({"stage": name, "engine": ENGINE_VERSION, "code": code, "job": job.data, "upstream": upstream,
                               "approvals": appr if name in ("approval", "storage", "publish") else None,
                               "options": {k: v for k, v in (options or {}).items() if isinstance(v, (str, int, float, bool))}})
            rec = state.stage(name)
            if state.is_fresh(name, key) and name not in ("publish",):
                log.write("stage_skip", stage=name, reason="checkpoint fresh")
                summary["stages"].append({"stage": name, "status": rec["status"], "resumed": True})
                upstream[name] = rec.get("outputs", {})
                _restore_artifacts(ctx, name, rec)
                if until == name:
                    break
                continue
            res, err = None, None
            for attempt in range(1, retries + 2):
                rec["attempts"] = rec.get("attempts", 0) + 1
                rec.update(status="running", started_at=time.time())
                state.save()
                log.write("stage_start", stage=name, attempt=attempt)
                t0 = time.monotonic()
                try:
                    res = fn(ctx)
                    err = None
                    break
                except StageFailed as e:  # deterministic failure: do not retry
                    err = e
                    break
                except TRANSIENT as e:
                    err = e
                    log.write("stage_retry", stage=name, attempt=attempt, error=str(e)[-500:])
                except Exception as e:  # noqa: BLE001
                    err = e
                    break
            seconds = round(time.monotonic() - t0, 2)
            if err is not None:
                rec.update(status="failed", error=str(err)[-2000:], seconds=seconds)
                state.save()
                log.write("stage_failed", stage=name, error=str(err)[-2000:], trace=traceback.format_exc()[-2000:])
                summary["stages"].append({"stage": name, "status": "failed", "error": str(err)[-600:], "seconds": seconds})
                summary["result"] = "failed"
                _write_summary(work_p, summary)
                return summary
            outs = {}
            for oname, p in (res.get("outputs") or {}).items():
                rel = str(Path(p).resolve().relative_to(work_p))
                outs[rel] = sha256_file(p)
            rec.update(status=res["status"], input_key=key if res["status"] in ("done", "skipped") else None,
                       outputs=outs, seconds=seconds, finished_at=time.time(), error=None,
                       info={k: v for k, v in res.items() if k not in ("outputs",)})
            state.save()
            log.write("stage_end", stage=name, status=res["status"], seconds=seconds)
            upstream[name] = outs
            summary["stages"].append({"stage": name, "status": res["status"], "seconds": seconds,
                                      **({"blockers": res["blockers"]} if res.get("blockers") else {})})
            if until == name:
                break
        statuses = [s["status"] for s in summary["stages"]]
        summary["result"] = ("published" if summary["stages"] and summary["stages"][-1]["stage"] == "publish" and statuses[-1] == "done"
                             else "awaiting_human" if any(s in ("blocked", "waiting_approval") for s in statuses) else "complete")
        log.write("run_end", result=summary["result"])
        _write_summary(work_p, summary)
    return summary


def _restore_artifacts(ctx: Ctx, name: str, rec: dict) -> None:
    for rel in rec.get("outputs", {}):
        if rel.endswith("ingest/loop.mp4"):
            ctx.artifacts["mezz_loop"] = ctx.work / rel
        if rel.endswith("remotion/loop.mp4"):
            ctx.artifacts["remotion_loop"] = ctx.work / rel


def _write_summary(work: Path, summary: dict) -> None:
    (work / "run-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")


def publish_from_store(store: str, prefix: str, work: str, approvals: str, ledger_path: str, options: dict | None = None) -> dict:
    """Run only stage 12 for a master already in private storage (used by the separate, manually dispatched
    publish workflow). The same gates apply: approvals bound to this master's hash, rights cleared, live flag."""
    from .stages import publish
    st = store if hasattr(store, "get") else open_store(store)
    w = Path(work).resolve()
    layout = {"master.mp4": "assembly/master.mp4", "thumbnail.jpg": "delivery/thumbnail.jpg"}
    for name, rel in layout.items():
        (w / rel).parent.mkdir(parents=True, exist_ok=True)
        st.get(f"{prefix}/{name}", w / rel)
    for name, rel in (("youtube-metadata", "delivery/youtube-metadata.json"), ("rights-record", "rights/rights-record.json")):
        (w / rel).parent.mkdir(parents=True, exist_ok=True)
        keys = sorted(k for k in _list(st, f"{prefix}/records") if k.startswith(name + "."))
        if not keys:
            raise RuntimeError(f"{name} record not found under {prefix}/records")
        st.get(f"{prefix}/records/{keys[-1]}", w / rel)
    digest = sha256_file(w / "assembly/master.mp4")
    if not prefix.endswith(digest[:12]):
        raise RuntimeError("master in storage does not match its content-addressed prefix")

    class _J:  # minimal job facade for the publish stage
        job_id = prefix.split("/")[-2]

    ctx = Ctx(job=_J(), work=w, log=EventLog(w / "events.jsonl"), store=st, ledger=ProductionLedger(ledger_path),
              approvals_path=Path(approvals), options=options or {})
    ctx.artifacts["master_sha256"] = digest
    with RunLock(w / ".lock"):
        return publish(ctx)


def _list(st, prefix: str) -> list[str]:
    if hasattr(st, "path"):
        d = st.path(prefix)
        return [p.name for p in d.iterdir()] if d.exists() else []
    p = st._run("lsf", f"{st.remote}/{prefix}")
    return [x.strip() for x in p.stdout.splitlines() if x.strip()]
