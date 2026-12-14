"""timeline-forge: reconstruct a multi-source event timeline with clock-skew
correction and causal chaining. Zero dependency.

Forensics rule: every derived timestamp shows the raw value, the applied skew
offset, and the corrected value — the reader can verify the correction.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone


@dataclass
class Event:
    source: str
    raw_ts: float
    ts: float            # after skew correction
    actor: str
    action: str
    detail: str
    seq: int = 0

    def iso(self) -> str:
        return datetime.fromtimestamp(self.ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    def as_dict(self) -> dict:
        return {"seq": self.seq, "iso": self.iso(), "raw_ts": self.raw_ts,
                "ts": round(self.ts, 3), "source": self.source, "actor": self.actor,
                "action": self.action, "detail": self.detail}


@dataclass
class Timeline:
    events: list[Event] = field(default_factory=list)
    skews: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"event_count": len(self.events), "skews": {k: round(v, 3) for k, v in self.skews.items()},
                "events": [e.as_dict() for e in self.events], "notes": self.notes}


# Recognised lines:
#   syslog: "Dec 10 03:12:04 host sshd[123]: Failed password for root from 1.2.3.4"
#   audit-like: "1702163520.500|auth|alice|sudo|sudo su"
#   ISO: "2026-12-10T03:12:04Z|web|bob|HTTP|GET /admin"
LINE_RE = re.compile(
    r"^(?:(?P<iso>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)|"
    r"(?P<epoch>\d{10}(?:\.\d+)?))"
    r"(?:[|\s]+(?P<rest>.+))?$"
)

# syslog: "Dec 10 03:12:04 host sshd[123]: message" (no year — use the given year or 1970)
SYSLOG_RE = re.compile(
    r"^(?P<mon>[A-Z][a-z]{2})\s+(?P<day>\d{1,2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+(?P<rest>.+)$"
)
MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}


def parse_epoch(s: str) -> float:
    return float(s)


def parse_syslog_prefix(rest: str) -> tuple[str, str]:
    """Extract process/actor and message from a syslog-ish rest line."""
    m = re.match(r"(\S+)\s+(.+)$", rest)
    if not m:
        return "unknown", rest
    proc = m.group(1)
    proc = re.sub(r"\[\d+\]$", "", proc)
    return proc, m.group(2)


def _split_rest(rest: str, source: str | None = None) -> tuple[str, str, str]:
    parts = [p.strip() for p in rest.split("|")]
    # Accept both "actor|action|detail" and "source|actor|action|detail":
    # if the first field equals the declared source, treat it as redundant.
    if source and len(parts) >= 4 and parts[0] == source:
        parts = parts[1:]
    if len(parts) >= 3:
        return parts[0], parts[1], "|".join(parts[2:])
    actor, action = parse_syslog_prefix(rest)
    return actor, action, rest


def parse_line(line: str, source: str, *, syslog_year: int = 2026) -> Event | None:
    line = line.strip()
    if not line:
        return None
    m = LINE_RE.match(line)
    if m:
        if m.group("iso"):
            dt = datetime.fromisoformat(m.group("iso").replace("Z", "+00:00"))
            raw = dt.timestamp()
        else:
            raw = parse_epoch(m.group("epoch"))
        actor, action, detail = _split_rest(m.group("rest") or "", source)
        return Event(source=source, raw_ts=raw, ts=raw, actor=actor,
                     action=action, detail=detail)
    sm = SYSLOG_RE.match(line)
    if sm:
        hh, mm, ss = (int(x) for x in sm.group("time").split(":"))
        dt = datetime(syslog_year, MONTHS.get(sm.group("mon"), 1),
                      int(sm.group("day")), hh, mm, ss, tzinfo=timezone.utc)
        rest = sm.group("rest")
        actor, action = parse_syslog_prefix(rest)
        return Event(source=source, raw_ts=dt.timestamp(), ts=dt.timestamp(),
                     actor=actor, action=action, detail=rest)
    return None


def estimate_skew(events: list[Event], anchor_source: str) -> dict[str, float]:
    """Estimate per-source offset from the anchor using median start-time delta.

    Assumption: the first event of each source happened at approximately the
    same wall-clock moment as the anchor's first event. This is an estimate,
    not a proof; the offset is reported so a human can accept or reject it.
    """
    if not events:
        return {}
    anchors = [e.raw_ts for e in events if e.source == anchor_source]
    if not anchors:
        return {}
    base = min(anchors)
    skews: dict[str, float] = {}
    for src in {e.source for e in events}:
        times = [e.raw_ts for e in events if e.source == src]
        if times:
            skews[src] = base - min(times)
    skews[anchor_source] = 0.0
    return skews


def build_timeline(events: list[Event], *, anchor_source: str | None = None,
                   correct_skew: bool = False) -> Timeline:
    tl = Timeline()
    if correct_skew:
        anchor = anchor_source or (events[0].source if events else "")
        skews = estimate_skew(events, anchor)
    else:
        skews = {}
    tl.skews = skews
    for e in events:
        e.ts = e.raw_ts + skews.get(e.source, 0.0)
    ordered = sorted(events, key=lambda e: (e.ts, e.source))
    for idx, e in enumerate(ordered, start=1):
        e.seq = idx
    tl.events = ordered
    if correct_skew and any(abs(v) > 0.001 for v in skews.values()):
        tl.notes.append("clock skew estimated by first-event alignment; offsets listed under skews")
    elif correct_skew:
        tl.notes.append("no significant clock skew detected")
    else:
        tl.notes.append("skew correction disabled; timestamps shown as raw values")
    return tl
