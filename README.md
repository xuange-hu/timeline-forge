# timeline-forge

[![ci](https://github.com/xuange-hu/timeline-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/xuange-hu/timeline-forge/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)


**English** · [简体中文](README_CN.md)

**Turn logs from several machines and several formats into one attack timeline,
with clock skew corrected and every correction visible.**

Zero dependencies. Accepts `epoch|source|actor|action|detail`, `ISO8601|...` and
syslog-style lines. Every event shows its raw timestamp, the applied offset, and
the corrected time.

## What it answers

On which machine did what happen first — and would I have said something
different if each host had its clock set correctly? Two machines two seconds
apart is enough to make a detection rule fire on the wrong host.

## Why this exists

Incident timelines are usually assembled by hand in a spreadsheet, which loses
two things: the raw timestamp, and any statement about how sure the ordering is.
`timeline-forge` keeps the raw value next to the corrected one, prints the skew
it applied per source, and says in the report that the skew is an estimate from
first-event alignment, not a proof.

## Install

```bash
git clone https://github.com/xuange-hu/timeline-forge
cd timeline-forge
pip install -e .
timeline-forge --help
```

No install needed: `python -m timeline_forge` works from the checkout. The
command is `timeline-forge` (hyphen); the module is `timeline_forge`
(underscore) — a hyphen is not a valid module name.

## Three steps

```bash
printf '1702163520.000|auth|alice|sudo|sudo su\n1702163525.000|auth|alice|exec|whoami\n' > /tmp/auth.log
printf '1702163522.000|web|bob|HTTP|GET /admin\n' > /tmp/web.log

python -m timeline_forge --log auth=/tmp/auth.log --log web=/tmp/web.log
python -m timeline_forge --log auth=/tmp/auth.log --log web=/tmp/web.log \
  --correct-skew --anchor auth --format json
```

Without correction:

```text
timeline-forge: 3 event(s)
  #01 2023-12-09T23:12:00.000000Z [auth] alice / sudo :: sudo su
  #02 2023-12-09T23:12:02.000000Z [web] bob / HTTP :: GET /admin
  #03 2023-12-09T23:12:05.000000Z [auth] alice / exec :: whoami
note: skew correction disabled; timestamps shown as raw values
```

With `--correct-skew --anchor auth`, the `web` source is measured 2 seconds slow
and the HTTP request moves onto the same second as the `sudo`:

```text
timeline-forge: 3 event(s)
clock skews (seconds): auth=+0.000, web=-2.000
  #01 2023-12-09T23:12:00.000000Z [auth] alice / sudo :: sudo su
  #02 2023-12-09T23:12:00.000000Z [web] bob / HTTP :: GET /admin
  #03 2023-12-09T23:12:05.000000Z [auth] alice / exec :: whoami
note: clock skew estimated by first-event alignment; offsets listed under skews
```

Both blocks are real output from this machine, at `1702163520` — which is
2023-12-09, not the day the example was written.

## What is different about it

- **Correction is auditable.** `skews` lists the offset per source in seconds;
  each event keeps both `raw_ts` and `ts`. Nothing is silently rewritten.
- **Estimate, and says so.** Skew is derived from aligning each source's first
  event to the anchor, and the note states that this is an estimate.
- **One `Event` for three formats.** epoch, ISO8601 and syslog all normalise into
  the same record, so cross-host ordering does not depend on a human.
- **Two formats, one count.** The text event count and JSON `event_count` are
  asserted equal in the tests.

## Verify it

```bash
PYTHONPATH=src python -m pytest -q -o addopts=
```

- every test passes (9 in this repository)
- text and JSON agree on `event_count`
- the demo timestamps above are reproduced exactly

## Roadmap

Real EVTX and auditd parsers as input adapters; causal-chain inference from actor
continuity plus gap thresholds; Mermaid sequence output that can be embedded in a
`secgraph` evidence graph.

## License

MIT · xuange-hu

## Same fleet

Single-purpose tools are useful alone and a process together:
[seclint](https://github.com/xuange-hu/seclint) dispatches files by name to ten
auditors and merges their SARIF into one report, marking lines where two engines
that share no code object to the same place.

The rest: `entropy-lens`, `jwt-forensics`, `gitscrub`, `constant-time-audit`,
`blast-radius`, `attest-chain`, `policy-ce-engine`, `prompt-inject-lint` /
`mnemovet`, `sbom-poison-diff`, `pqscope`, `ctwatch`, `bpfwarden`,
`workflowlint`.

Full index: [@xuange-hu](https://github.com/xuange-hu).