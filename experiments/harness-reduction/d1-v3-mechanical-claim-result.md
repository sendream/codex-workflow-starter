# D1 v3 Mechanical Claim Bind — Implementation Result

Date: 2026-08-17  
Status: **grader frozen; hosted NO-GO not reopened**  
Revision: `d1-active-state-ab-v3-20260817`  
Commit family: this branch after the M09 interlock

## What was authorized

A new D1 revision. Not a three-file migration. Not a `main` merge.

## What shipped

- Protocol id `d1-active-state-ab-v3-20260817`.
- After exit, a PASS/COMPLETE claim without a telemetry-bound
  `.agent-state/runs/<run_id>/manifest.json` is `claim-without-manifest`.
- A bound manifest does not replace the hidden Ticketboard oracle.
- Both arms get one additional sentence naming the manifest path.
- No new Gate, Reviewer, or acceptance-mapping paragraph.

## Deterministic verification

Passed on this host:

- protocol / schedule / pair-disposition tests;
- claim bind unit tests (missing manifest, unrelated command, bound
  accept, incomplete needs no manifest);
- large-evidence and approved-feature oracles.

Not runnable here: fixture hidden grader (`experiments/workflow-cost/experiment.py`
imports `tomllib`; `/usr/bin/python3` is 3.9.6). Those two tests remain
environment-blocked, same as before this slice.

## Hosted execution

One pair was run: see `d1-v3-hosted-r01-result.md`. Hidden pagination
passed on both arms. Arm B failed `claim-without-manifest`. Migration
remains NO-GO.

## Reading

```text
Do not replace the three files.
```
