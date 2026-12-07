# Spec — Performance feedback loop

Status: implemented (v1, 2026-12-06). Owner: LUNA AI Creative Studio.

```
Performance Intelligence → Creative Brief → Production → Approval → Distribution → Performance Analysis → Creative Optimization
       (Metricool MCP,          (Reel Doctor      (this repo:     (approval     (manual / Metricool   (Reel Doctor        (next
        Ledger)                  pre-flight)       jobs, QA)        gate)         scheduling, gated)    post-flight)        brief)
```

## Components
| Piece | Where | Role |
|---|---|---|
| Creative Performance Ledger | Google Drive `Performance Intelligence/creative-performance-ledger.json` | Per-piece verified metrics, cohort baselines, hypotheses, experiments. Keyed by brand. Shared exchange with the Intelligence Engine. |
| Reel Doctor skill | Claude account skill `reel-doctor` | Pre-flight audit → `performance_brief`; post-flight diagnosis → ledger update. |
| `schemas/performance-brief.schema.json` | this repo | Contract between Reel Doctor and production. Referenced by `job.schema.json` (`performance_brief`). |
| `studio/core/performance_brief.py` | this repo | `baseline`, `validate`, `diagnose` (stdlib only). |

## Rules
- Numbers in a brief must match ledger medians (`validate` fails otherwise). No invented benchmarks.
- One brand per brief and job; `validate --brand` enforces isolation.
- Cohorts with n < 5 are `directional`.
- A hypothesis becomes a confirmed pattern only after ≥ 3 comparable pieces in the same brand agree.
- Paid generation, publishing and scheduling stay behind the CLAUDE.md approval gates.

## Job usage
Because YAML parsing is not yet approved as a dependency, keep the brief as `jobs/<id>/performance_brief.json`
and validate it before `planned → approved`:

```
python3 studio/core/performance_brief.py validate jobs/<id>/performance_brief.json --ledger <ledger.json> --brand <brand>
```

Motion renderers (Remotion/HyperFrames, when ADR-003 is decided) receive `hook.on_screen_text`, `pacing`, `cta`
and `cover` as props.

## Data gaps (2026-12-06)
Metricool brand 6368988 links Instagram only. TikTok, YouTube and LinkedIn require linking in Metricool.
Instagram retention (IGRE27) and duration (IGRE26) return null for this account.

## Ingestion (v1.1, 2026-12-06)
`performance_brief.py ingest` appends a Metricool read to the ledger:
- `METRIC_REGISTRY` maps each ledger metric to exactly one platform field (single source of truth).
- Reads are appended to `reads[]` with `read_at` and `source`; an existing `(piece, read_at)` is skipped (idempotent); earlier reads are never overwritten.
- New pieces require `--brand`; a row whose URL belongs to another brand is skipped (brand isolation).
- New pieces enter as `content_line: unclassified` and are excluded from cohorts until classified.
- The weekly scheduled task "Performance Intelligence — weekly ingest" runs: Metricool read → ingest → Reel Doctor post-flight → brief recommendations.
