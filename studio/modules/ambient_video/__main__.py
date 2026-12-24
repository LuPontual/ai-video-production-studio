"""CLI: python3 -m studio.modules.ambient_video {run,validate,fixtures} ...

  run JOB.json --work DIR --store local:DIR [--ledger FILE] [--approvals FILE] [--until STAGE] [--preset medium]
  validate JOB.json
  publish --store SPEC --prefix BRAND/JOB/SHA12 --work DIR --approvals FILE --ledger FILE
  fixtures OUT_DIR [--loop-s 10] [--track-s 40] [--tracks 3] [--duration 120] [--bad-seam]

Exit codes: 0 complete/published, 2 waiting for a human gate (normal for an unattended run), 1 failure.
"""
import argparse
import json
import sys

from . import fixtures, pipeline
from .job import Job


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ambient_video")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("job"); r.add_argument("--work", required=True); r.add_argument("--store", required=True)
    r.add_argument("--ledger"); r.add_argument("--approvals"); r.add_argument("--until"); r.add_argument("--retries", type=int, default=1)
    r.add_argument("--preset", default="medium", help="x264 preset for the one-time loop encode")
    v = sub.add_parser("validate"); v.add_argument("job")
    pb = sub.add_parser("publish", help="stage 12 only, for a master already in private storage")
    pb.add_argument("--store", required=True); pb.add_argument("--prefix", required=True); pb.add_argument("--work", required=True)
    pb.add_argument("--approvals", required=True); pb.add_argument("--ledger", required=True)
    f = sub.add_parser("fixtures"); f.add_argument("out"); f.add_argument("--loop-s", type=float, default=10)
    f.add_argument("--track-s", type=float, default=40); f.add_argument("--tracks", type=int, default=3)
    f.add_argument("--duration", type=float, default=120); f.add_argument("--bad-seam", action="store_true")
    f.add_argument("--slot", default="2099-01-01"); f.add_argument("--job-id", default="synthetic-smoke")
    a = ap.parse_args(argv)
    if a.cmd == "validate":
        errs = Job(a.job).validate()
        print(json.dumps({"valid": not errs, "errors": errs}, indent=2))
        return 0 if not errs else 1
    if a.cmd == "publish":
        res = pipeline.publish_from_store(a.store, a.prefix, a.work, a.approvals, a.ledger)
        print(json.dumps({k: v for k, v in res.items() if k != "outputs"}, indent=2, default=str))
        return 0 if res["status"] == "done" else 2
    if a.cmd == "fixtures":
        print(fixtures.make(a.out, loop_s=a.loop_s, track_s=a.track_s, n_tracks=a.tracks, duration_s=a.duration,
                            bad_seam=a.bad_seam, slot=a.slot, job_id=a.job_id))
        return 0
    s = pipeline.run(a.job, a.work, a.store, a.ledger, a.approvals, a.until, a.retries, {"x264_preset": a.preset})
    print(json.dumps(s, indent=2, ensure_ascii=False))
    return {"complete": 0, "published": 0, "awaiting_human": 2}.get(s.get("result"), 1)


if __name__ == "__main__":
    sys.exit(main())
