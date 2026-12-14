# Mix P14

P13 with only its adaptive-register rows changed. 19,702 rows, sha256 (first 16) `1e10bc0e099d231d`.
File: `runs/local_dec5/r20_build/p14s/mix.jsonl` (not in the repo).

## How it was built

1. `build_mix.py` was run with P13's sources, caps and exemptions plus `reg6=r20_build/reg6/rows.jsonl`
   after `live21`, capped at `reg6/adaptive_register:800` (output `r20_build/p14/`, manifest in
   `manifest_full_rebuild.json` here). That rebuild passed the overlap check (0 rows) and holds 1,440
   adaptive-register rows: `reg6` 800, live rounds 35, recall round 365, plus 240 no-reasoning copies.
2. A full rebuild reshuffles other modes as well (3,394 rows differed from P13, 800 intended). So P14 is
   P13's file with each adaptive-register row replaced, in place, by an adaptive-register row from the
   rebuild. Every other row and its position is P13's. 1,029 rows differ from P13; all are
   adaptive-register rows.

## What it tests

Against P13: the style round `reg6` (children who ask for textbook words, a long summary, every step at
once, or say they are confused). Nothing else differs.

## Exceptions to the gate

`reg6`, `jb7`, `ot7`, `spb10` carry no outside-judge verdicts (judge out of credit). They must be judged
before any paid run.
