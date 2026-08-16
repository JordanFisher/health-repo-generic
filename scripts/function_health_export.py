#!/usr/bin/env python3
"""Extract full biomarker history from a Function Health CLI sync.

The community `function-health` CLI (https://github.com/daveremy/function-health-mcp)
stores its data under ``~/.function-health/exports/<date>/``. Its own
``results.json`` / ``export`` / ``summary`` commands are **lossy** — they keep
only each biomarker's *current* value and discard the history. The complete
longitudinal record lives in ``report.json`` under
``data.biomarkerResultsRecord[].biomarkerResults`` (a per-marker list of every
draw). This script reads that field directly so we get true trends.

Two-step workflow (the CLI half needs auth, so it is run by the user):

    1.  function-health sync          # pulls latest data into ~/.function-health
    2.  uv run python scripts/function_health_export.py --trends

Re-run after each sync — Function drips new markers from a single draw out over
~a week, so the latest "round" is often partial and fills in over time.

NOTE on ranges: Function flags values against its *optimal* band, not the lab's
clinical reference range, so a "*" / out-of-range flag is not necessarily
clinically abnormal (a marker can flag as non-optimal while still being high-normal).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DEFAULT_EXPORTS_DIR = Path.home() / ".function-health" / "exports"


def find_latest_report(exports_dir: Path) -> Path:
    """Return the report.json from the most recent export dir (all hold the full report)."""
    if not exports_dir.is_dir():
        sys.exit(f"No exports found at {exports_dir}. Run `function-health sync` first.")
    dated = sorted(d for d in exports_dir.iterdir() if d.is_dir() and _is_date(d.name))
    for d in reversed(dated):
        report = d / "report.json"
        if report.is_file():
            return report
    sys.exit(f"No report.json found under {exports_dir}. Run `function-health sync` first.")


def _is_date(name: str) -> bool:
    parts = name.split("-")
    return len(parts) == 3 and all(p.isdigit() for p in parts)


def parse_history(report: Path) -> dict[str, list[dict[str, Any]]]:
    """marker name -> list of {date, value, units, ref, oor}, sorted by date ascending."""
    data = json.loads(report.read_text()).get("data", {})
    records = data.get("biomarkerResultsRecord", [])
    history: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        name = (rec.get("biomarker") or {}).get("name", "")
        if not name:
            continue
        points = []
        for b in rec.get("biomarkerResults", []):
            date = b.get("dateOfService", "")[:10]
            if not date:
                continue
            points.append(
                {
                    "date": date,
                    "value": b.get("testResult", ""),
                    "units": b.get("measurementUnits", ""),
                    "ref": b.get("questReferenceRange") or rec.get("rangeString", ""),
                    "oor": bool(b.get("testResultOutOfRange")),
                }
            )
        if points:
            history[name] = sorted(points, key=lambda p: p["date"])
    return history


def _filter(history: dict, markers: list[str]) -> dict:
    if not markers:
        return history
    needles = [m.lower() for m in markers]
    return {k: v for k, v in history.items() if any(n in k.lower() for n in needles)}


def print_trends(history: dict[str, list[dict[str, Any]]]) -> None:
    dates = sorted({p["date"] for pts in history.values() for p in pts})
    name_w = min(40, max((len(n) for n in history), default=20))
    header = "MARKER".ljust(name_w) + "  " + "  ".join(d.ljust(11) for d in dates)
    print(header)
    print("-" * len(header))
    for name in sorted(history):
        by_date = {p["date"]: p for p in history[name]}
        cells = []
        for d in dates:
            p = by_date.get(d)
            cells.append(((p["value"] + ("*" if p["oor"] else "")) if p else "·").ljust(11))
        print(name[:name_w].ljust(name_w) + "  " + "  ".join(cells))
    print("\n* = flagged vs Function's OPTIMAL band, not necessarily clinically abnormal.")


def print_latest(history: dict[str, list[dict[str, Any]]]) -> None:
    latest = max((p["date"] for pts in history.values() for p in pts), default=None)
    if not latest:
        sys.exit("No results found.")
    print(f"Latest draw: {latest}\n")
    print("MARKER".ljust(40), "VALUE".ljust(14), "REF".ljust(22), "PRIOR")
    for name in sorted(history):
        pts = history[name]
        cur = next((p for p in pts if p["date"] == latest), None)
        if not cur:
            continue
        prior = [p for p in pts if p["date"] < latest]
        prior_s = f"{prior[-1]['value']} ({prior[-1]['date']})" if prior else "—"
        val = f"{cur['value']} {cur['units']}".strip()
        print(name[:39].ljust(40), val[:13].ljust(14), (cur["ref"] or "")[:21].ljust(22), prior_s)


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Extract full biomarker history from Function Health sync."
    )
    ap.add_argument(
        "--exports-dir", type=Path, default=DEFAULT_EXPORTS_DIR, help="~/.function-health/exports"
    )
    ap.add_argument(
        "--markers",
        default="",
        help="Comma-separated substrings to filter (e.g. 'ldl,ferritin,tsh')",
    )
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--trends", action="store_true", help="Full trend table (default)")
    mode.add_argument(
        "--latest", action="store_true", help="Most recent draw only, with prior value"
    )
    mode.add_argument("--json", action="store_true", help="Structured JSON of full history")
    args = ap.parse_args()

    report = find_latest_report(args.exports_dir)
    history = _filter(
        parse_history(report), [m.strip() for m in args.markers.split(",") if m.strip()]
    )

    if args.json:
        print(json.dumps(history, indent=2))
    elif args.latest:
        print_latest(history)
    else:
        print_trends(history)


if __name__ == "__main__":
    main()
