#!/usr/bin/env python3
"""Record resumable, concurrency-safe timing events for PISR generation runs."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Iterator
import uuid


class TimingError(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def read_document(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise TimingError(f"Timing file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise TimingError(f"Invalid timing JSON in {path}: {exc}") from exc
    if not isinstance(value, dict) or not isinstance(value.get("events"), list):
        raise TimingError(f"Invalid timing document: {path}")
    return value


def write_document(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        Path(temporary).replace(path)
    except Exception:
        Path(temporary).unlink(missing_ok=True)
        raise


@contextmanager
def locked_document(path: Path) -> Iterator[dict[str, Any]]:
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        document = read_document(path)
        yield document
        refresh_summary(document)
        write_document(path, document)


def metadata(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise TimingError(f"Invalid --metadata-json: {exc}") from exc
    if not isinstance(parsed, dict):
        raise TimingError("--metadata-json must be a JSON object")
    return parsed


def refresh_summary(document: dict[str, Any]) -> None:
    completed = [event for event in document["events"] if event.get("duration_ms") is not None]
    stage_totals: Counter[str] = Counter()
    stage_counts: Counter[str] = Counter()
    status_counts: Counter[str] = Counter()
    for event in document["events"]:
        stage_counts[str(event.get("stage", "unknown"))] += 1
        status_counts[str(event.get("status", "unknown"))] += 1
        if event.get("duration_ms") is not None:
            stage_totals[str(event["stage"])] += int(event["duration_ms"])
    wall_clock_ms: int | None = None
    if document.get("run_finished_at"):
        wall_clock_ms = max(
            0,
            round(
                (parse_time(document["run_finished_at"]) - parse_time(document["run_started_at"]))
                .total_seconds()
                * 1000
            ),
        )
    document["summary"] = {
        "wall_clock_ms": wall_clock_ms,
        "completed_event_count": len(completed),
        "running_event_count": sum(
            1 for event in document["events"] if event.get("status") == "running"
        ),
        "stage_totals_ms": dict(sorted(stage_totals.items())),
        "stage_event_counts": dict(sorted(stage_counts.items())),
        "status_event_counts": dict(sorted(status_counts.items())),
    }


def command_init(args: argparse.Namespace) -> None:
    path = Path(args.path).expanduser().resolve()
    if path.exists() and not args.replace:
        document = read_document(path)
        print(json.dumps(document, indent=2, ensure_ascii=False))
        return
    document = {
        "schema_version": 1,
        "campaign_id": args.campaign_id,
        "backend": args.backend,
        "run_started_at": now(),
        "run_finished_at": None,
        "events": [],
        "summary": {},
    }
    refresh_summary(document)
    write_document(path, document)
    print(json.dumps(document, indent=2, ensure_ascii=False))


def command_start(args: argparse.Namespace) -> None:
    path = Path(args.path).expanduser().resolve()
    event = {
        "event_id": f"evt-{uuid.uuid4().hex}",
        "stage": args.stage,
        "job_id": args.job_id,
        "ratio": args.ratio,
        "attempt": args.attempt,
        "status": "running",
        "started_at": now(),
        "ended_at": None,
        "duration_ms": None,
        "metadata": metadata(args.metadata_json),
    }
    with locked_document(path) as document:
        if document.get("run_finished_at"):
            raise TimingError("Cannot start an event after the run was finalized")
        document["events"].append(event)
    print(json.dumps(event, ensure_ascii=False))


def command_finish(args: argparse.Namespace) -> None:
    path = Path(args.path).expanduser().resolve()
    finished: dict[str, Any] | None = None
    with locked_document(path) as document:
        for event in document["events"]:
            if event.get("event_id") != args.event_id:
                continue
            if event.get("status") != "running":
                raise TimingError(f"Event is not running: {args.event_id}")
            ended_at = now()
            event["ended_at"] = ended_at
            event["duration_ms"] = max(
                0,
                round(
                    (parse_time(ended_at) - parse_time(event["started_at"])).total_seconds()
                    * 1000
                ),
            )
            event["status"] = args.status
            event["metadata"].update(metadata(args.metadata_json))
            finished = event
            break
        if finished is None:
            raise TimingError(f"Unknown timing event: {args.event_id}")
    print(json.dumps(finished, ensure_ascii=False))


def command_finalize(args: argparse.Namespace) -> None:
    path = Path(args.path).expanduser().resolve()
    with locked_document(path) as document:
        running = [event["event_id"] for event in document["events"] if event.get("status") == "running"]
        if running:
            raise TimingError(f"Cannot finalize with running events: {running}")
        if not document.get("run_finished_at"):
            document["run_finished_at"] = now()
        result = document
    print(json.dumps(result, indent=2, ensure_ascii=False))


def command_status(args: argparse.Namespace) -> None:
    document = read_document(Path(args.path).expanduser().resolve())
    refresh_summary(document)
    print(json.dumps(document, indent=2, ensure_ascii=False))


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Record PISR generation timing events")
    commands = result.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init")
    init.add_argument("--path", required=True)
    init.add_argument("--campaign-id", required=True)
    init.add_argument("--backend", default="chatgpt-native-image")
    init.add_argument("--replace", action="store_true")
    init.set_defaults(func=command_init)

    start = commands.add_parser("start")
    start.add_argument("--path", required=True)
    start.add_argument("--stage", required=True)
    start.add_argument("--job-id")
    start.add_argument("--ratio")
    start.add_argument("--attempt", type=int, default=1)
    start.add_argument("--metadata-json")
    start.set_defaults(func=command_start)

    finish = commands.add_parser("finish")
    finish.add_argument("--path", required=True)
    finish.add_argument("--event-id", required=True)
    finish.add_argument(
        "--status",
        choices=(
            "succeeded",
            "failed",
            "throttled",
            "skipped",
            "timed_out",
            "cancelled",
            "superseded",
        ),
        required=True,
    )
    finish.add_argument("--metadata-json")
    finish.set_defaults(func=command_finish)

    finalize = commands.add_parser("finalize")
    finalize.add_argument("--path", required=True)
    finalize.set_defaults(func=command_finalize)

    status = commands.add_parser("status")
    status.add_argument("--path", required=True)
    status.set_defaults(func=command_status)
    return result


def main() -> None:
    try:
        args = parser().parse_args()
        args.func(args)
    except TimingError as exc:
        raise SystemExit(f"Error: {exc}") from exc


if __name__ == "__main__":
    main()
