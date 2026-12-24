# Ambient long-form production engine (Module 3) — Cozy Dream Nights

Status: implemented and tested locally on 2026-12-24 (branch `claude/cozy-production-engine-2026-12-24`, based on
`recovery/phase1-2026-12-19`). Not merged, not deployed, never published. Evidence:
`docs/audits/2026-12-24-ambient-engine-evidence.md`.

## What it does

One command turns an approved job manifest into a 3h33 master plus a review package, and stops at a human gate:

```
python3 -m studio.modules.ambient_video run JOB.json --work DIR --store local:DIR|rclone:REMOTE:PATH --ledger FILE
python3 -m studio.modules.ambient_video publish --store … --prefix BRAND/JOB/SHA12 --approvals FILE --ledger FILE
python3 -m studio.modules.ambient_video fixtures OUT [--bad-seam]       # synthetic, non-musical test inputs
```
Exit codes: `0` complete/published · `2` waiting for a person (normal unattended result) · `1` failure.
Dependencies: Python 3.11+ stdlib and system FFmpeg/FFprobe 6.1. numpy is used only if present (speed-up).

## Stage map (the 13 requirements)

| # | Requirement | Stage / file | How |
|---|---|---|---|
| 1 | Creative brief and asset intake | `intake` · `job.py` | Manifest validation (`schemas/longform-job.schema.json`); every original pinned by SHA-256; mismatch = stop |
| 2 | Brand and visual direction validation | `brand` | Brand isolation (`cozy-dreamy-night` only), native 1920×1080 unless an upscale is explicitly approved, 16:9, fps, loop length, no audio in the visual loop, rain needs its own approval; non-machine rules become a mandatory creative checklist |
| 3 | Existing video and audio ingestion | `ingest` | Loop → mezzanine (H.264 closed GOP, no B-frames, BT.709) encoded once; `existing_master` mode references an already-rendered master read-only (no re-render) |
| 4 | Seamless loop verification (last → first) | `loop_verify` | Motion extrapolation: for frame triples (a,b,c) the error of c vs 2b−a, worst 20×20 block; the seam (last-1,last→first and last,first→second) must not exceed 1.5× the clip's interior p99; frozen seam and black frames rejected |
| 5 | FFmpeg long-form assembly | `assemble` | Stream-copy concat of the verified loop straight into the master (no 3h33 re-encode, no second full copy on disk); seeded playlist, per-track level match, crossfades, looped ambience, fades; disk preflight |
| 6 | Remotion where necessary | `remotion` | Optional: renders the base loop with the existing `motion/` project (e.g. `CozyNightLoop`) when the job asks; fails loudly if Node deps are not installed (install needs approval) |
| 7 | Audio loudness and continuity | `qa` | Integrated −16 LUFS ±1, true peak ≤ −1 dBTP, short-term jumps ≤ 6 LU over 3 s, no ≥3 s dropouts, packet-level timestamp continuity over every join, exact frame count, A/V sync; 60 s review preview (start, first join, end) |
| 8 | Thumbnail and YouTube metadata | `delivery` | 1280×720 JPEG frame grab (< 2 MB), title ≤ 100, no `<`/`>`, description ≤ 5,000 bytes, tags ≤ 500, no health/guarantee claims, synthetic-media disclosure must be stated |
| 9 | Commercial rights records | `rights` | One record per asset (owner, licence, commercial use, evidence, verifier); publish blocked unless all verified |
| 10 | Human approval queue | `approval` | `approval-request.json` with master SHA-256; approvals (`creative`, `rights`, `publish`) must name that hash; any re-render voids them |
| 11 | Private, persistent storage | `storage` · `storage.py` | Write-once store; masters content-addressed, records content-addressed by their own hash; rclone backend uses `--immutable`; no share links |
| 12 | YouTube publishing with gates | `publish` · `youtube.py` | Dry run by default; live only with all approvals + rights + `YT_PUBLISH_ENABLED=1` + OAuth secrets; always `private`; resumable upload with retry/resume |
| 13 | Logs, failure recovery, duplicate prevention | `pipeline.py` · `ledger.py` | Append-only `events.jsonl` with every exact command, checkpointed stages (skipped when inputs + code + outputs unchanged), retry on transient errors, run lock, production ledger: one job per daily slot, one job per content key, one upload per master hash |

## Cloud orchestration decision

**GitHub Actions in the private repository `LuPontual/lullia-studio`**, engine checked out from this repository at a
pinned ref (`.github/workflows/cozy-daily-production.yml`, `cozy-publish.yml` there).

- Simplest reliable option already in use: both repos already ran Actions successfully (n8n heartbeat run
  48361381510 on 2026-12-09; Cozy research runs 48558926779 / 48559143290 on 2026-12-10).
- Private repo, because Actions logs and artifacts of a public repo are visible to anyone — the engine code is public
  here, the jobs, approvals and run history are not.
- n8n is not needed for a daily batch (no webhooks); its POC stays as the option for event-driven extras.
- `workflow_dispatch` only works once the workflow file is on the default branch → activation needs Luciana's merge.

Verified limits (sources in the evidence file): private-repo Linux runner 2 vCPU / 8 GB RAM / 14 GB SSD; 6 h per job;
GitHub Free includes 2,000 min/month and 500 MB artifact storage (Pro: 3,000 min / 1 GB); Linux 2-core overage
US$0.006/min; YouTube `videos.insert` = 1 unit in the Video Uploads bucket, 100/day, 256 GB max; uploads over 15 min
need a verified YouTube account; max 12 h or 256 GB per video.

## What the engine does not solve

- **Originality per day.** It assembles, checks and packages. One *original* video per day still needs a new approved
  scene and enough approved music each day; reusing the same loop and tracks would be repetitive content.
- **Rights.** It records and enforces; it cannot verify a licence by itself (e.g. Suno plan terms).
- **Storage size.** A real 1080p master is several GB (2–8 Mbit/s ⇒ 3.2–12.8 GB for 3h33). The runner's 14 GB disk and
  a free 15 GB Drive bound how long masters can be kept; a retention policy needs approval.
