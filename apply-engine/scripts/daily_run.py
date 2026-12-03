#!/usr/bin/env python3
"""One unattended day: install private files, pick postings, fill them, submit what the gate passes.

Steps (the BOT_HANDOFF.md routine, without a human in the loop):
  1. scripts/install-private.py ../private/   (re-points profile.resume_path at this machine)
  2. scripts/daily_targets.py --max N         (SimplifyJobs feed, NY/remote first)
  3. apply_engine apply --url URL             (at most 3 at once; never submits)
  4. apply_engine auto-confirm --max M        (gate-checked submissions, daily cap enforced)
  5. apply_engine digest

Every tried posting is recorded in internship-apps/seen-postings.json so it is not
retried tomorrow. Prints one DAILY_RUN_RESULT: {json} line at the end.

Usage (from apply-engine/):
  python scripts/daily_run.py --targets 15 --submit 5
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent
REPO = ENGINE.parent
DATA = REPO / "internship-apps"
SEEN = DATA / "seen-postings.json"
PY = sys.executable
APPLY_TIMEOUT_S = 20 * 60


def run(args: list[str], timeout: int | None = None) -> tuple[int, dict]:
    try:
        proc = subprocess.run([PY, *args], cwd=ENGINE, capture_output=True, text=True, timeout=timeout,
                              encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return 124, {"status": "error", "error": "timeout"}
    result: dict = {}
    for line in (proc.stdout or "").splitlines():
        if line.startswith("APPLY_ENGINE_RESULT:"):
            try:
                result = json.loads(line.split(":", 1)[1])
            except json.JSONDecodeError:
                pass
    if not result and proc.returncode:
        result = {"status": "error", "error": (proc.stderr or proc.stdout or "")[-500:]}
    return proc.returncode, result


def load_seen() -> dict:
    try:
        data = json.loads(SEEN.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", type=int, default=15)
    ap.add_argument("--submit", type=int, default=5)
    ap.add_argument("--parallel", type=int, default=3)
    args = ap.parse_args()

    if not os.environ.get("WORKDAY_DEFAULT_PASSWORD"):
        print("WARNING: WORKDAY_DEFAULT_PASSWORD missing; Workday postings will fail", file=sys.stderr)

    install = subprocess.run([PY, "scripts/install-private.py", str(REPO / "private")], cwd=ENGINE,
                             capture_output=True, text=True)
    if "private files OK" not in install.stdout:
        print("DAILY_RUN_RESULT: " + json.dumps({"status": "error", "step": "install-private",
                                                  "output": install.stdout[-1000:] + install.stderr[-1000:]}))
        return 2

    picked = subprocess.run([PY, "scripts/daily_targets.py", "--max", str(args.targets)], cwd=ENGINE,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    targets = [json.loads(line) for line in picked.stdout.splitlines() if line.strip().startswith("{")]
    if picked.returncode:
        print("DAILY_RUN_RESULT: " + json.dumps({"status": "error", "step": "daily_targets",
                                                  "output": picked.stderr[-1000:]}))
        return 2

    def apply_one(t: dict) -> dict:
        code, res = run(["-m", "apply_engine", "apply", "--url", t["url"]], timeout=APPLY_TIMEOUT_S)
        return {**t, "exit": code, "status": res.get("status", "error"), "queue_id": res.get("queue_id")}

    with ThreadPoolExecutor(max_workers=max(1, min(3, args.parallel))) as pool:
        applied = list(pool.map(apply_one, targets))

    seen = load_seen()
    today = datetime.now(timezone.utc).date().isoformat()
    for row in applied:
        seen[str(row["id"])] = {"date": today, "url": row["url"], "company": row["company"],
                                "title": row["title"], "status": row["status"]}
    SEEN.parent.mkdir(parents=True, exist_ok=True)
    SEEN.write_text(json.dumps(seen, indent=2), encoding="utf-8")

    _, confirmed = run(["-m", "apply_engine", "auto-confirm", "--max", str(args.submit)], timeout=60 * 60)
    _, digest = run(["-m", "apply_engine", "digest"], timeout=300)

    summary = {
        "status": "ok",
        "date": today,
        "tried": [{k: r[k] for k in ("company", "title", "ats", "status")} for r in applied],
        "submitted": confirmed.get("submitted", []),
        "held": confirmed.get("held", {}),
        "digest": digest.get("path") or digest.get("digest"),
    }
    print("DAILY_RUN_RESULT: " + json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
