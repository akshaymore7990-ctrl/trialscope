"""Command-line entry point."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error

from .core import CSV_FIELDS, fetch_trials, render_markdown, summarize


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="trialscope",
        description="Clinical trial landscape report from ClinicalTrials.gov.")
    p.add_argument("-c", "--condition", help='e.g. "ALS"')
    p.add_argument("-i", "--intervention", help='e.g. "tofersen"')
    p.add_argument("-s", "--sponsor", help='e.g. "Biogen"')
    p.add_argument("--status", action="append",
                   help="RECRUITING, COMPLETED, ... (repeatable)")
    p.add_argument("-n", "--max", type=int, default=200, help="max trials (default 200)")
    p.add_argument("--md", help="write markdown report to this file (default: stdout)")
    p.add_argument("--csv", help="write trial table to CSV")
    p.add_argument("--json", help="write trial table to JSON")
    args = p.parse_args(argv)

    if not (args.condition or args.intervention or args.sponsor):
        p.error("give at least one of --condition, --intervention, --sponsor")

    try:
        trials = fetch_trials(condition=args.condition, intervention=args.intervention,
                              sponsor=args.sponsor, statuses=args.status,
                              max_results=args.max)
    except (urllib.error.URLError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    label = " / ".join(x for x in (args.condition, args.intervention, args.sponsor) if x)
    summary = summarize(trials)
    summary["capped"] = len(trials) >= args.max
    if summary["capped"]:
        print(f"warning: hit the -n cap ({args.max}); results are a sample. "
              "Use a higher -n for the full landscape.", file=sys.stderr)
    report = render_markdown(label, summary, trials)

    if args.md:
        with open(args.md, "w", encoding="utf-8") as f:
            f.write(report)
    else:
        print(report)

    rows = [t.to_row() for t in trials]
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            w.writeheader()
            w.writerows(rows)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
