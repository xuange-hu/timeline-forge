import json
import subprocess
import sys
from datetime import datetime, timezone

from timeline_forge import Event, build_timeline, estimate_skew, parse_line

TS = datetime(2026, 12, 10, 3, 12, 4, tzinfo=timezone.utc).timestamp()


def test_parse_epoch_pipe_format():
    ev = parse_line(f"{TS:.3f}|auth|alice|sudo|sudo su", "auth")
    assert ev and ev.actor == "alice" and ev.action == "sudo"
    assert ev.detail == "sudo su"
    # source-less variant also parses
    ev2 = parse_line(f"{TS:.3f}|alice|sudo|sudo su", "auth")
    assert ev2 and ev2.actor == "alice" and ev2.action == "sudo"


def test_parse_iso_format():
    ev = parse_line("2026-12-10T03:12:04Z|web|bob|HTTP|GET /admin", "web")
    assert ev and abs(ev.raw_ts - TS) < 1
    assert ev.actor == "bob" and ev.action == "HTTP" and ev.detail == "GET /admin"


def test_parse_syslog_ssh_failure():
    ev = parse_line("Dec 10 03:12:04 host sshd[123]: Failed password for root from 1.2.3.4", "host")
    assert ev and "Failed password" in ev.detail
    # syslog has no year; parse_year defaults and the raw timestamp is retained
    assert ev.actor == "host" and ev.action.startswith("sshd")


def test_chronological_order_and_sequence():
    e1 = Event("a", TS, TS, "u", "login", "ok")
    e2 = Event("a", TS - 10, TS - 10, "u", "fail", "bad")
    tl = build_timeline([e1, e2])
    assert [e.action for e in tl.events] == ["fail", "login"]
    assert [e.seq for e in tl.events] == [1, 2]


def test_skew_correction_shows_offset():
    events = [
        Event("anchor", 1000.0, 1000.0, "u", "a", ""),
        Event("laggard", 990.0, 990.0, "u", "b", ""),  # 10s behind
    ]
    skews = estimate_skew(events, "anchor")
    assert skews["laggard"] == 10.0
    tl = build_timeline(events, anchor_source="anchor", correct_skew=True)
    assert all(abs(e.ts - 1000.0) < 0.001 for e in tl.events)
    assert any("skews" in n for n in tl.notes)


def test_no_skew_note_when_disabled():
    tl = build_timeline([Event("a", 1.0, 1.0, "u", "a", "")])
    assert any("disabled" in n for n in tl.notes)


def test_cli_multi_log_formats_agree(tmp_path):
    a = tmp_path / "a.log"
    a.write_text(f"{TS:.3f}|auth|alice|sudo|sudo su\n{TS+5:.3f}|auth|alice|exec|whoami\n", encoding="utf-8")
    b = tmp_path / "b.log"
    b.write_text(f"{TS+2:.3f}|web|bob|HTTP|GET /admin\n", encoding="utf-8")
    base = [sys.executable, "-m", "timeline_forge", "--log", f"auth={a}", "--log", f"web={b}"]
    txt = subprocess.run(base + ["--format", "text"], capture_output=True, text=True, encoding="utf-8")
    js = subprocess.run(base + ["--format", "json"], capture_output=True, text=True, encoding="utf-8")
    assert txt.returncode == js.returncode == 0
    data = json.loads(js.stdout)
    assert data["event_count"] == 3
    assert data["event_count"] == txt.stdout.count(" / ")
    assert [e["seq"] for e in data["events"]] == [1, 2, 3]
