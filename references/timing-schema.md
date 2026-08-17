# PISR generation timing contract

Use one resumable `run/timings.json` for the entire task. Timing is diagnostic
only: it must not change products, prompts, quality gates, retries, ratios, or
the order of creative decisions.

## Ownership

- Master initializes and finalizes the run clock.
- Master records classification, curation, branch handoff, plan writing, and
  downstream Naming / Grain handoff durations.
- Imagen records attachment preflight, prompt packaging, anchor generation,
  Replacement Gate review, corrective retry, ratio derivative, and output
  validation durations.
- Each native call gets its own event. Concurrent events may overlap, so summed
  work time can exceed wall-clock time.

## File shape

```json
{
  "schema_version": 1,
  "campaign_id": "batch-id",
  "backend": "chatgpt-native-image",
  "run_started_at": "2026-08-17T00:00:00+00:00",
  "run_finished_at": null,
  "events": [{
    "event_id": "evt-...",
    "stage": "imagen.anchor-generation",
    "job_id": "batch-001-source-original",
    "ratio": "9x16",
    "attempt": 1,
    "status": "succeeded",
    "started_at": "...",
    "ended_at": "...",
    "duration_ms": 48123,
    "metadata": {}
  }],
  "summary": {
    "wall_clock_ms": null,
    "stage_totals_ms": {},
    "stage_event_counts": {},
    "status_event_counts": {},
    "running_event_count": 0
  }
}
```

## Required stages

Record these when they occur:

- `master.classification`
- `master.curation`
- `master.branch-handoff`
- `master.plan-write`
- `imagen.attachment-preflight`
- `imagen.prompt-packaging`
- `imagen.anchor-generation`
- `imagen.replacement-gate`
- `imagen.corrective-anchor-retry`
- `imagen.ratio-derivative`
- `imagen.output-validation`
- `handoff.naming`
- `handoff.grain`

Use `job_id`, `ratio`, and `attempt` for job-specific events. Use metadata for
non-sensitive operational facts such as active concurrency limit, result
method, gate outcome, or throttle kind. Never store credentials or full prompts.

Use these terminal statuses for stalled native attempts:

- `timed_out`: the soft lease expired and the executor quarantined the attempt;
- `cancelled`: cancellation was explicitly confirmed before a result arrived;
- `superseded`: the attempt returned after another valid attempt had already
  become the winner.

Keep the original native-call event tied to its exact attempt. When a timeout
is detected, finish that event as `timed_out` with cancellation state and soft
lease in metadata. A later provider callback may add a separate diagnostic
event or update attempt state, but it must never rewrite an accepted result.
Record a confirmed cancellation or late losing result with its own terminal
status so wall-clock analysis can distinguish service latency, cancellation,
and duplicate work.

## Commands

```bash
TIMER="$HOME/.codex/skills/pisr-aigc-master/scripts/run_timing.py"
TIMINGS="/absolute/task/run/timings.json"

python3 "$TIMER" init --path "$TIMINGS" --campaign-id batch-id \
  --backend chatgpt-native-image

python3 "$TIMER" start --path "$TIMINGS" \
  --stage imagen.anchor-generation --job-id batch-001-source-original \
  --ratio 9x16 --attempt 1

python3 "$TIMER" finish --path "$TIMINGS" --event-id evt-... \
  --status succeeded

# A six-minute lease expired; the attempt is quarantined for controlled retry.
python3 "$TIMER" finish --path "$TIMINGS" --event-id evt-... \
  --status timed_out \
  --metadata-json '{"soft_timeout_seconds":360,"cancel_state":"unknown"}'

python3 "$TIMER" finalize --path "$TIMINGS"
```

Capture the `event_id` returned by `start` and finish that exact event after
the operation. On resume, retain completed events and finish or explicitly
skip any stale running event before launching a replacement operation.
