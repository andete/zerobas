<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The control stack: `FOR`, `GOSUB` and trap frames

How the measurements and decisions behind this page came about is in [archive/spec-basic-trapsvc.md](archive/spec-basic-trapsvc.md). The page below states what the code does now. The address map is in [concepts/memory-map.md](concepts/memory-map.md), the trap model in [concepts/interrupts-and-traps.md](concepts/interrupts-and-traps.md), the `DEF FN` frame in [spec-basic-fnpool.md](spec-basic-fnpool.md) and the stack room an expression needs in [spec-basic-deepexpr-guard.md](spec-basic-deepexpr-guard.md).

## 1. Where control frames live

`GOSUB` frames, `FOR` frames, trap service records and `DEF FN` frames come from one pool that grows down in memory. Nothing is a fixed array, so no frame count is built in; the pool's size is the limit. The Z80 machine stack runs in the same region, directly below the pool's frontier.

```
  variables and arrays, growing up      [PRGEND+2 .. ARYEND+2)
  free gap
  machine stack and frames, growing down   <- CSP, the frontier
  CTLTOP = strheap_varceil()
  file blocks (MAXFILES)
  string space                          [floor .. MEMSIZ), C = min(HIMEM, text ceiling)
```

The cells, all in [basic/sysvars.inc](../basic/sysvars.inc):

| cell | holds |
|---|---|
| `CTLTOP` | the pool's top, equal to the published `STKTOP` |
| `CSP` | the frontier: the base of the newest frame |
| `GSP` | the base of the newest `GOSUB` frame, `CTLTOP` when there is none |
| `FSP` | the floor of the `FOR` run: the `FOR` frames are `[CSP, FSP)` |
| `TSP` | the newest trap service record, valid only while `TRAPSVC` is non-zero |
| `TRAPSVC` | the number of live service records |
| `CTLLIM` | the pool's collision floor, `ARYEND+2` (section 6) |

At rest `CSP`, `GSP`, `FSP`, `TSP` and `CTLTOP` are equal.

`CTLTOP` is the file-block table's base less the string space: `min(HIMEM, text ceiling) - (MAXFILES+1) * 267 - 2 - string space`. This is the arithmetic the references publish as `STKTOP`, measured on the VG-8020 and the CF-3300 ([scratchpad/ctlstack_probe.py](../scratchpad/ctlstack_probe.py)): `CLEAR n` lowers it by exactly the change in `n`, `CLEAR n,addr` puts it at `addr - 269 - MAXFILES * 267 - n`, and each `MAXFILES` channel moves it by 267. The references take their frames from the memory `FRE(0)` reports, 7 bytes per `GOSUB` level and 25 per `FOR`.

`strheap_varceil` answers the lower of `CTLTOP` and `CSP`, so a new variable or array cannot grow into live frames, and `FRE(0)` is that ceiling less `ARYEND`: every live frame lowers it by the frame's size.

What moves the pool. `ctl_reset` ([basic/str-engine.asm](../basic/str-engine.asm)) sets `CSP`, `GSP`, `FSP` and `TSP` to a freshly derived `CTLTOP`, so it empties the pool, and it is called from:

- `clear_vars`, which is `RUN`, `NEW`, `CLEAR n`, `CLEAR n,addr`, `MAXFILES = n` (it ends in `CLEAR`'s wipe) and cold boot, which calls `ctl_reset` a second time once the sub-ROM is known;
- the line store: storing or deleting a program line empties the pool, because the frames hold pointers into text the edit moves;
- a control-stack overflow (section 5).

`CLEAR` then slides the live machine stack down by the amount the frontier fell. A rejected `CLEAR` changes nothing. A `FOR` typed in direct mode survives the end of its line and does not survive `NEW` or `CLEAR`.

What the references do, in measured terms. A `GOSUB` recursion ends in Out of memory at about 4000 levels on the VG-8020 and about 3300 on the CF-3300, and the depth moves with free memory: +2000 bytes of string space costs 286 frames on both. With `HIMEM` pinned by `CLEAR 200,&HC000` both reach the same depth. Abandoned trap dispatches are never reclaimed (section 4). Probes: [basic_probe_stackpool.py](../probes/basic/basic_probe_stackpool.py), [basic_probe_trapdepth.py](../probes/basic/basic_probe_trapdepth.py). The frame contents of the references were not read; only their sizes and their answers are used ([reference-stack-frames.md](reference-stack-frames.md)).

## 2. Frame kinds and layouts

Offsets run from the frame's base, the lowest address. Words are little-endian.

**`GOSUB` frame, 7 bytes** (`GOSUB_FRAME`), pushed by `gosub_push` in [basic/program.asm](../basic/program.asm):

| offset | field |
|---|---|
| 0 | `CURLINE`: the line to resume in |
| 2 | the text pointer to resume at, the end of the `GOSUB` statement |
| 4 | `prevFSP`: the `FOR` floor before this frame |
| 6 | `gdelta`: 0, or 3 when a trap service record sits between the previous `GOSUB` frame and its `FOR` floor |

The previous `GOSUB` frame is `prevFSP + gdelta`. Pushing sets `GSP` and `FSP` to the new base.

**`FOR` frame, 25 bytes** (`FOR_FRAME`), pushed by `ex_for`:

| offset | field |
|---|---|
| 0 | name byte 1, name byte 0, the variable's type: the match key |
| 3 | limit slot: a type byte and 8 bytes |
| 12 | step slot, same shape |
| 21 | `CURLINE` of the `FOR` |
| 23 | the text pointer of the loop body |

An `int16` slot uses two of its 8 bytes. When the limit is `int16` its spare bytes at offsets 6 and 7 cache the loop variable's entry address for `nx_fast`. A `FOR` push leaves `FSP` alone.

**Trap service record, 3 bytes** (`TRAP_FRAME`), pushed by `check_traps` in [basic/traps.asm](../basic/traps.asm):

| offset | field |
|---|---|
| 0 | `prevTSP`: the older record |
| 2 | the trap index |

A dispatch pushes the `GOSUB` frame, then the record directly below it, and sets `TSP` and `FSP` to the record. Frame and record together are 10 bytes. The record is therefore outside the `FOR` run. The records chain through `prevTSP`, newest first.

**`DEF FN` frame**: see [spec-basic-fnpool.md](spec-basic-fnpool.md). It is taken from the same frontier and chained through `FNSP`; no `GOSUB` or `FOR` frame can lie above one, because an `FN` body is an expression.

`ctl_alloc` (HL = size; CF clear and HL = base on success, CF set when full) lowers `CSP` and, through `ctl_reloc` in [basic/cload.asm](../basic/cload.asm), moves the live part of the machine stack, `[SP, old CSP)`, down by the frame's size, adjusting `SAVSTK`, so that no return address stays above the new frame. The run loop re-bases `SP` on `CSP` at every line, which also reclaims stack left behind by frames that were popped.

## 3. How `NEXT`, `RETURN` and `RESUME` search the frames

**`NEXT`** looks only in the `FOR` run `[CSP, FSP)`, newest frame first. A bare `NEXT` takes the top frame. A named `NEXT` compares the three key bytes, so `FOR A%` does not match `NEXT A`, and each frame it passes is closed (`CSP` rises over it). Reaching `FSP` raises `NEXT without FOR` (ERR 1), with every `FOR` frame in the run already closed. The list form `NEXT B,A` is [spec-basic-nxlist.md](spec-basic-nxlist.md).

Because `FSP` is the base of the newest `GOSUB` frame (or of a trap record), a `FOR` opened before that `GOSUB` is outside the run, and a `NEXT` inside the subroutine cannot see it. It raises ERR 1. Both references answer the same, measured on the VG-8020 and the CF-3300 with `x.nxgos`, `x.nxdeep` and `x.nxagain` in [basic_probe_ctlcross.py](../probes/basic/basic_probe_ctlcross.py); `x.retfor` pins the other direction. No per-frame type tag is needed, and no walk past a `GOSUB` frame exists.

When the `NEXT` matches, the loop either continues (the frame stays, the body's text pointer is resumed) or ends (the frame is popped, `CSP` rises by 25, and the statement after `NEXT`, or the next name of a list, runs).

**`RETURN`** (`ex_return`):

1. If `TRAPSVC` is non-zero it calls `trap_return_check` (section 4). The test is one RAM load on every `RETURN`.
2. If `GSP` equals `CTLTOP` there is no `GOSUB` frame: every open `FOR` is dropped (`CSP := FSP`) and ERR 3 `RETURN without GOSUB` is raised, before any argument is parsed.
3. Otherwise `ret_frame` ([basic/files.asm](../basic/files.asm)) reads the frame, sets `FSP := prevFSP`, `CSP := base + 7` and `GSP := prevFSP + gdelta`. The one store to `CSP` frees the frame, every `FOR` opened since it and a trap record below it. `RETURN <line>` pops the same way and then branches.

**`RESUME`**, `RESUME NEXT` and `RESUME <line>` never touch the pool. An error handled by `ON ERROR` keeps the frames standing, as on both references (row `one` in [basic_probe_gosuboom.py](../probes/basic/basic_probe_gosuboom.py)); the handler runs at the stack depth the error established.

## 4. Leaving a trap handler without `RETURN`

The trap model is in [concepts/interrupts-and-traps.md](concepts/interrupts-and-traps.md). What matters here is the frame bookkeeping.

A dispatch fires an entry only when its state is exactly ON and a pending event is latched. It sets the entry to in service, pushes the `GOSUB` frame and the record (section 2) and adds one to `TRAPSVC`. The handler's own `RETURN` is recognised by pointer identity: `TSP + 3 == GSP`. Then `trap_return_check` pops the record, subtracts one from `TRAPSVC`, switches the entry back to ON unless the handler changed its state, and re-raises the pending flag if an event latched during the handler.

If the handler is left any other way, by `GOTO` or by `RESUME <line>` (also when an error in the handler was trapped), then:

- the entry stays in service, so it never fires again;
- the `GOSUB` frame and the record stay in the pool, 10 bytes per abandoned dispatch, and `TRAPSVC` stays non-zero;
- `RESUME NEXT` landing on the handler's `RETURN` is not an abandonment: the trap is switched back on.

A later `... ON` statement turns the entry on again (in service to ON), but it does not remove the leaked frame or record, so the next abandoned dispatch leaks again. A later `RETURN` that reaches the newest leaked `GOSUB` frame is taken as the trap's own: it pops the record, re-enables the entry if it is still in service, and resumes where the trap interrupted the program.

This is measured on the VG-8020 and the CF-3300 with `ON INTERVAL`, which is the only self-firing trap, and zerobas agrees on every row ([basic_probe_trapsvc.py](../probes/basic/basic_probe_trapsvc.py)): `int.resume` and `int.goto` leave the trap dead, `int.resnext` keeps it alive, `int.six` completes nine leak-and-re-arm cycles. The `KEY`, `STRIG`, `SPRITE` and `STOP` traps share `check_traps`, `ct_find`, `set_state` and `trap_return_check` with `INTERVAL`, and nothing on the abandonment path depends on the trap index except the table lookup; that is a reading of the code, not a measurement for those four.

How deep it can go. Nothing counts abandoned dispatches; the leak ends when the pool is full (section 5). On the references twenty abandoned dispatches cost 24 frames of recursion depth; zerobas leaks the same way and is gated to a band, not to a rate (`d.ctl20` and `d.depth20` in [basic_probe_trapdepth.py](../probes/basic/basic_probe_trapdepth.py)). A handler that re-enables its own trap and then returns normally leaks nothing (`d.selfarm`, `9 0` on all three machines).

What clears it:

- `RUN`, `NEW`, `CLEAR` and `MAXFILES = n`: `clear_vars` calls `ctl_reset` and then `trap_init`, which disarms every trap and zeroes `TRAPSVC`. A killed trap cannot come back through a stale record ([scratchpad/clrarm_probe.py](../scratchpad/clrarm_probe.py), measured on the VG-8020: an armed `ON INTERVAL` fires 0 times after `CLEAR`).
- Storing or deleting a program line empties the pool but not the trap table.
- A control-stack overflow empties the pool and zeroes `TRAPSVC`, and leaves entries in service.

## 5. Depth limits and the errors they raise

A frame push refuses when the new base would be less than `CTLLIM` plus `CTL_FRAME_MARGIN` (256 bytes, one page), or when `CSP` would wrap (an uninitialised pool, `CSP = 0`, refuses everything). The margin leaves room for the machine stack below the frontier. The VG-8020 refuses a frame with about 130 bytes left, so zerobas gives up a few frames sooner near the end of memory ([basic_probe_gosuboom.py](../probes/basic/basic_probe_gosuboom.py), `edge`).

The reachable depth is therefore a property of the memory map: it falls with every variable and array (the floor `CTLLIM` rises), with `CLEAR n`, with `MAXFILES`, and with a lowered `HIMEM`. The absolute depth is not gated, because the references cannot agree on it either; what is gated is the model (section 7).

Errors:

- **Out of memory (ERR 7)** from `GOSUB`, `FOR`, a trap dispatch (either the frame or the record) and a nested `DEF FN` call, all through `gosub_stk_over`. It empties the whole pool with `ctl_reset` and zeroes `TRAPSVC`, as the VG-8020 does: in the handler of a trapped overflow `FRE(0)` reads nearly all memory, a `RETURN` is `RETURN without GOSUB` and a `NEXT` finds no frame. A trapped plain error inside one `GOSUB` keeps its frame ([basic_probe_gosuboom.py](../probes/basic/basic_probe_gosuboom.py), rows `ret` and `one`). The word at `SAVSTK` is left alone, so the abort or trap still unwinds to the run loop.
- **`NEXT without FOR` (ERR 1)** and **`RETURN without GOSUB` (ERR 3)**: section 3.
- No separate "stack overflow" error exists.

`FRE(0)` counts the frames as they stand. On the references 10 nested `GOSUB`s lower it by 70 bytes (7 per level, 25 per `FOR`), measured with [scratchpad/ctlfre_probe.py](../scratchpad/ctlfre_probe.py). Here `FRE(0)` is `min(CTLTOP, CSP) - ARYEND`, so each live frame lowers it by its size, and [sub/frelive.asm](../sub/frelive.asm) subtracts the evaluator's live depth on top.

Evaluator and `DEF FN` depth share the pool only at its lower edge. Expression recursion runs on the machine stack below `CSP` and is refused against `CTLLIM + STK_EVAL_RESERVE` by `stk_guard`, as [spec-basic-deepexpr-guard.md](spec-basic-deepexpr-guard.md) describes. A nested `DEF FN` call saves its live parameter prefix as a pool frame (`fnf_save` in [sub/deffn.asm](../sub/deffn.asm)) and refuses with ERR 7 when the frame would fall below `CTLLIM`, or when fewer than 256 bytes would remain between where `SP` would land and `CTLLIM`. No separate nesting cap exists; unbounded `DEF FNA(X)=FNA(X)` ends in Out of memory.

## 6. `CTLLIM`

`CTLLIM` is a stored copy of `ARYEND+2`, the lowest byte the variable and array region does not own. `STREND` is published as `ARYEND` by the same routine. `ARYEND` is found by walking the array chain, which only the sub-ROM can do, and a `CALSLT` on every push is too slow (`FOR I=1 TO 1000:GOSUB 100:NEXT` pushes a thousand times), so every reader takes the stored value. `CTLTOP` is the only other stored derivation; its inputs change only at `CLEAR`, `MAXFILES` and boot, and `clear_vars` rewrites it there.

`strheap_ctllim` in [sub/strheap.asm](../sub/strheap.asm) is the one definition. It is called from exactly three places:

- `scv_alloc`, after a scalar is created;
- `ary_alloc`, after an array is created;
- `sh_ctl_reset`, the sub-ROM half of `ctl_reset`, so at every reset.

Readers: `ctl_alloc` (push floor), `fnf_save` (`DEF FN` frame), `stk_guard`, `stk_room` and `cl_not` (expression stack room), the `FRE(n)` scan in [sub/frelive.asm](../sub/frelive.asm), and the `PLAY` parser's headroom test.

The failure to guard against is a stale value that is too low: a path that grows the region without refreshing it lets frames land inside live variables, silently. A stale value that is too high only costs depth. `ERASE` shrinks the region and does not refresh, which is the safe direction until the next allocation refreshes it. Any new path that grows the variable or array region must call `strheap_ctllim`.

## 7. Gates

| target | what it holds |
|---|---|
| `make stackpool-acceptance` | the allocation model: depth responds to `CLEAR n` and `CLEAR n,addr`, linearly, and the references agree exactly with `HIMEM` pinned. A relation, never an absolute depth. |
| `make ctlcross-acceptance` | section 3's `NEXT` rows: all five agree between both references and zerobas |
| `make trapdepth-acceptance` | the reference leak rate, zerobas leaking inside a band, and the `d.selfarm` guard |
| `make trapsvc-acceptance` | section 4's rows, including `int.nest` (a `GOSUB` inside a handler must leave the handler's own return recognised); each two-window row's first number is an arming guard checked before any verdict |
| `make ctllim-acceptance` | section 6: each row drives the pool to its floor and counts changed cells, which must be zero, with a scalar-only row, an array row and a control row |
| `make gosuboom-acceptance` | the frame margin and what a trapped overflow leaves |
| `make dimedge-acceptance`, `make parennest-acceptance`, `make deffn-strict` | the stack-room edges and `DEF FN` depth against the VG-8020 |
| `make unit-test` | [tests/test_ctl_reloc.py](../tests/test_ctl_reloc.py): `ctl_alloc`'s live-stack move, with no emulator |

The `ctllim` and `trapsvc` gates are checked by cutting the code they guard ([scratchpad/ctllim_knives.py](../scratchpad/ctllim_knives.py), [scratchpad/trapsvc_calib.py](../scratchpad/trapsvc_calib.py)): removing a `strheap_ctllim` call reddens the rows whose last growth went through that call, and cutting the in-service-to-ON value in `trap_return_check` reddens the rows that depend on the re-enable. The `ctllim` rows prove the two known call sites; a third growth path without a refresh would be caught only if a row exercises it.
