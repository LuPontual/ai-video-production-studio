# Evidence — ambient long-form engine (2026-12-24)

Environment: cloud container, Ubuntu 24.04, ffmpeg 6.1.1-3ubuntu5 (same apt build as GitHub's ubuntu-24.04 image),
Python 3.13. Full-length runs pinned to **2 cores** (`taskset -c 0,1`) to approximate a private-repo GitHub runner
(2 vCPU). This container's CPU is not the runner's CPU, so cloud timings must be confirmed by one approved cloud run.
All inputs are synthetic and non-musical (`fixtures.py`: procedural periodic loop; pink/brown/white/blue noise beds).
No account, API, upload, purchase or publication was involved.

## Unit and gate tests
`python3 -m unittest -v tests.ambient_video.test_pipeline`
```
test_01_runs_to_the_human_gate (EndToEnd.test_01_runs_to_the_human_gate) ... ok
test_02_resume_skips_finished_stages (EndToEnd.test_02_resume_skips_finished_stages) ... ok
test_03_approvals_bound_to_master_hash (EndToEnd.test_03_approvals_bound_to_master_hash) ... ok
test_04_duplicate_slot_and_content_refused (EndToEnd.test_04_duplicate_slot_and_content_refused) ... ok
test_05_changed_original_is_rejected (EndToEnd.test_05_changed_original_is_rejected) ... ok
test_bad_seam_blocks_production (LoopGate.test_bad_seam_blocks_production) ... ok
test_ledger_refuses_second_upload_of_same_master (StoreAndLedger.test_ledger_refuses_second_upload_of_same_master) ... ok
test_store_is_write_once (StoreAndLedger.test_store_is_write_once) ... ok
test_body_is_always_private (Uploader.test_body_is_always_private) ... ok
test_resumable_upload_recovers_from_a_503 (Uploader.test_resumable_upload_recovers_from_a_503) ... /usr/lib/python3.13/unittest/case.py:606: ResourceWarning: unclosed <socket.socket fd=3, family=2, type=1, proto=0, laddr=('127.0.0.1', 43875)>
Ran 10 tests in 37.033s
OK
```
Covered: run to the human gate; resume skips finished stages; approvals must name the master's SHA-256; second job for
the same daily slot refused; changed original (hash mismatch) refused; bad loop seam (40 px jump) refused;
write-once store; second upload of the same master refused; resumable upload against a local fake server that fails
one chunk with 503 (recovers, byte-exact); upload body always private.

## Full-length run: 3h33 (12,780 s) master, 1920×1080, 24 fps
Job: 10 s seamless loop × 1,278 repetitions (stream copy), 6 beds × 300 s → 44-entry seeded playlist with 4 s
crossfades, looped ambience, fades. Command:
`taskset -c 0,1 python3 -m studio.modules.ambient_video run fx/job.json --work work-sp --store local:store --ledger ledger.json --preset medium`

| Stage | Seconds | Result |
|---|---|---|
| intake (validation + SHA-256 pinning + slot claim) | 0.6 | pass |
| brand | 1.3 | pass |
| ingest (one-time loop encode) | 3.3 | pass |
| loop_verify | 1.1 | pass — seam error 3.6 vs interior p99 6.65 (limit 10.0) |
| assemble (stream-copy video + 3h33 audio bed, encoded-peak check) | 571 | pass |
| qa (packet continuity + EBU R128 over 3h33 + preview) | 142 | pass |
| delivery, rights, approval, storage, publish | ~1.2 | approval **waiting**, publish **blocked** (as designed) |
| **Total wall clock** | **721** | exit code 2 = waiting for a person |

QA on the master: duration 12,780.000 s; 306,720 frames (expected 306,720); max timestamp step 0.0417 s across all
1,278 joins; A/V 12,780.000 / 12,780.000 s; **−16.1 LUFS** (target −16 ±1); **−2.4 dBTP** (max −1); largest 3 s
short-term change 4.1 LU; no dropouts. Re-run of the same job: every stage resumed from checkpoints in **1.5 s**.
A second job claiming the same slot: refused ("duplicate: slot … already belongs to job bench-3h33").

Failures found and fixed on the way (all caught by the engine's own QA, none hidden):
1. Two-pass `loudnorm`: assemble 1,382 s and true peak −0.9 dBTP → QA fail. Replaced by per-track level matching.
2. 48 kHz limiter: true peak 0.0 dBTP → QA fail (inter-sample peaks). Limiter now 4× oversampled.
3. Sparse-impulse (velvet) noise fixture: +0.8 dBTP after AAC → removed from fixtures; the engine now measures the
   *encoded* true peak and trims gain (bounded), or stops with a clear reason if loudness and peak cannot both pass.
4. B-frames made the stream-copy cut 2 frames long → mezzanine now has no B-frames, closed GOPs.

Synthetic master size: 352 MB (flat test pattern compresses unrealistically well). Real 1080p ambient footage will be
far larger; see sizing below.

## Verified external limits (read on 2026-12-24)
- GitHub-hosted Linux runner: public repos 4 CPU / 16 GB / 14 GB SSD; **private repos 2 CPU / 8 GB / 14 GB SSD** —
  https://docs.github.com/en/actions/reference/runners/github-hosted-runners
- Job time limit **6 h**; artifact storage 500 MB (Free), 1 GB (Pro); cache 10 GB per repo —
  https://docs.github.com/en/actions/reference/limits
- Included minutes: Free **2,000/month**, Pro 3,000/month — https://docs.github.com/billing/reference/product-usage-included
- Standard runners in public repos are free; Linux 2-core rate **US$0.006/min** —
  https://docs.github.com/en/billing/concepts/product-billing/github-actions
- YouTube `videos.insert`: **1 unit** in the Video Uploads bucket, **100 calls/day**, max 256 GB —
  https://developers.google.com/youtube/v3/docs/videos/insert
- YouTube: uploads > 15 min need a verified account; max **12 h or 256 GB** — https://support.google.com/youtube/answer/71673
- The plan of the LuPontual GitHub account could not be read with this session's token (`plan: null`): Free vs Pro unverified.

## Sizing (estimates; assumptions explicit)
Master size = bitrate × 12,780 s: 2 Mbit/s → 3.2 GB · 5 Mbit/s → 8.0 GB · 8 Mbit/s → 12.8 GB. The private runner's
14 GB disk holds at most one master plus small files (the engine needs ~1.15× master free and checks before assembling),
so the CRF must keep real masters ≲ 8 GB. Historical Drive files give a hint, not a measurement of the target format:
`Rio_Teste_60s_com_Musica.mp4` 10.97 MB / 60 s at 1280×720 ≈ 1.5 Mbit/s including audio.

Daily Actions minutes (private repo), conservative / base / optimistic:
- production run: 45 / 25 / 15 min (measured 12 min engine time on 2 cores + install, checkout, hashing, store upload)
- publish run (download from store + upload to YouTube, 5–8 GB): 20 / 10 / 5 min
- month (30 days): **1,950 / 1,050 / 600 min** → within 2,000 (Free) in all three if nothing else uses minutes;
  conservative is at the edge. Over the allowance: US$0.006/min (e.g. 300 extra min ≈ US$1.80).

## Not verified / not done
- No GitHub Actions run of the new workflows (needs Luciana's approval and the workflow on the default branch).
- No real Cozy asset was processed: Drive media could not be pulled into this container; the NYC 3h33 master and
  Brasília long-form assets were not found in Drive or in either repository.
- Remotion stage not exercised (Node dependencies are not installed in this checkout; installing needs approval).
- rclone store and live YouTube upload not exercised (need account connections).
