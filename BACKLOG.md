# Backlog

Work queue for this fork. The workflow is described in `AGENTS.md`, "Autonomous
workflow".

- **Proposed**: candidates (often added by the triage agent). The owner reviews them.
- **Ready**: approved, in priority order. The implementer takes the **first** item
  that has no `agent/<ID>-…` branch yet.
- **Done**, **Parked**, **Rejected**: history. Triage never re-proposes these.

Only the owner moves items into *Ready* or *Rejected*.

## Item format

```
### B-001 · <short title>
- Type: upstream-fix | fork
- Upstream: Instagram/LibCST#1234 (or "none")
- Context: what is wrong or wanted, with a minimal reproduction if possible.
- Acceptance: testable criteria, e.g. "parse_module(<code>) round-trips; new test in X".
- Notes: optional (confidence, hints, constraints).
```

Next free ID: **B-001**

## Ready

_(empty)_

## Proposed

_(empty)_

## Done

_(empty)_

## Parked

_(empty)_

## Rejected

_(empty)_
