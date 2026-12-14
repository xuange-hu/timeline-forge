"""CLI: timeline-forge build --log SRC=PATH [--log SRC2=PATH2] [--correct-skew]
                              [--format text|json] [--anchor SRC]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import Event, Timeline, build_timeline, parse_line


def render_text(tl: Timeline) -> str:
    lines = [f"timeline-forge: {len(tl.events)} event(s)"]
    if tl.skews:
        lines.append("clock skews (seconds): " + ", ".join(
            f"{k}={v:+.3f}" for k, v in tl.skews.items()))
    for e in tl.events:
        lines.append(f"  #{e.seq:02d} {e.iso()} [{e.source}] {e.actor} / {e.action} :: {e.detail}")
    for note in tl.notes:
        lines.append(f"note: {note}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="timeline-forge")
    ap.add_argument("--log", action="append", required=True, metavar="SRC=PATH",
                    help="repeatable: source-name=path-to-log")
    ap.add_argument("--correct-skew", action="store_true")
    ap.add_argument("--anchor", help="source name to anchor skew correction")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    args = ap.parse_args(argv)

    events: list[Event] = []
    for spec in args.log:
        if "=" not in spec:
            print(f"error: --log expects SRC=PATH, got {spec!r}", file=sys.stderr)
            return 2
        src, path = spec.split("=", 1)
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                ev = parse_line(line, src)
                if ev:
                    events.append(ev)

    tl = build_timeline(events, anchor_source=args.anchor, correct_skew=args.correct_skew)
    if args.format == "json":
        print(json.dumps(tl.as_dict(), indent=2, ensure_ascii=False))
    else:
        print(render_text(tl))
    return 0


if __name__ == "__main__":
    sys.exit(main())
