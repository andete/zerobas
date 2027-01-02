<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# The control stack: `FOR`, `GOSUB` and trap frames

How the measurements and decisions behind this page came about is in [archive/spec-basic-trapsvc.md](archive/spec-basic-trapsvc.md). The page below states what the code does now. The address map is in [concepts/memory-map.md](concepts/memory-map.md), the trap model in [concepts/interrupts-and-traps.md](concepts/interrupts-and-traps.md), the `DEF FN` frame in [archive/spec-basic-fnpool.md](archive/spec-basic-fnpool.md) and the stack room an expression needs in [spec-basic-deepexpr-guard.md](archive/spec-basic-deepexpr-guard.md).

## 1. Where control frames live

`FOR` and `GOSUB` frames are on the machine stack, as on the references. There is no array of them and no count: the memory between the variables and the stack is the limit.

```
  variables and arrays, growing up      [VARTAB .. STREND)
  free gap
  the running statement's stack
  FOR and GOSUB frames, newest first       <- SAVSTK, the newest frame
  a zero word                              STKTOP - 2
  string space                             (STKTOP .. MEMSIZ]
  file blocks (MAXFILES)
```

Three published cells ([basic/sysvars.inc](../basic/sysvars.inc)) describe it:

| cell | holds |
|---|---|
| `STKTOP` | the top of the stack |
| `SAVSTK` | the newest frame, or the zero word when there is none; set to `SP` again at every statement, behind the hook `H.NEWS`, as on the references ([savstk_probe.out](../evidence/savstk_probe.out)) |
| `STREND` | the first free byte above the arrays: the floor (section 6) |

Every frame starts with a token: `$82` (`FOR`) or `$8D` (`GOSUB`). A search starts at `SAVSTK` and goes up by the size of each frame it passes; the zero word is neither token and ends it. Each statement starts with `SP` two below `SAVSTK`, its one word being the return to the run loop, at every depth. That, the frames' order and the tokens are the same on the VG-8020, the CF-3300 and the NMS 8250 ([evidence/frames_probe.out](../evidence/frames_probe.out)).

`STKTOP` is the file-block table's base less the string space: `min(HIMEM, text ceiling) - (MAXFILES+1) * 267 - 2 - string space`. The references use the same arithmetic, measured on the VG-8020 and the CF-3300 ([evidence/ctlstack_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/ctlstack_probe.py)): `CLEAR n` lowers it by exactly the change in `n`, `CLEAR n,addr` puts it at `addr - 269 - MAXFILES * 267 - n`, and each `MAXFILES` channel moves it by 267.

`SAVSTK` is also the variables' ceiling, so a new variable or array cannot grow into live frames, and `FRE(0)` counts from it: every live frame lowers it by the frame's size, 7 bytes per `GOSUB` and 25 per `FOR`.

`ctl_reset` ([basic/island-font.asm](../basic/island-font.asm)) drops every frame: it writes the zero word under `STKTOP` and points `SAVSTK` at it. It is called from:

- `clear_vars`, which is `RUN`, `NEW`, `CLEAR n`, `CLEAR n,addr`, `MAXFILES = n` (it ends in `CLEAR`'s wipe) and cold boot;
- the line store: storing or deleting a program line drops the frames, because they hold pointers into text the edit moves;
- `Out of memory` (section 5).

`CLEAR` starts the machine stack anew under the new `STKTOP` before it wipes anything. A `FOR` typed in direct mode survives the end of its line and does not survive `NEW` or `CLEAR`.

A routine that asks for the version line at start-up (`$7D31`, called by a disk ROM) may have its stack at `STKTOP` itself, so that routine sets `SAVSTK` and writes no zero word; the run that follows does.

What the references do at the limit. A `GOSUB` recursion ends in Out of memory at about 4000 levels on the VG-8020 and about 3300 on the CF-3300, and the depth moves with free memory: +2000 bytes of string space costs 286 frames on both. With `HIMEM` pinned by `CLEAR 200,&HC000` both reach the same depth. Abandoned trap dispatches are never reclaimed (section 4). Probes: [basic_probe_stackpool.py](../probes/basic/basic_probe_stackpool.py), [basic_probe_trapdepth.py](../probes/basic/basic_probe_trapdepth.py).

## 2. Frame kinds and layouts

Offsets run from the frame's base, the lowest address. Words are little-endian.

**`GOSUB` frame, 7 bytes** (`GOSUB_FRAME`), pushed by `gosub_push` in [basic/program.asm](../basic/program.asm), byte for byte the references':

| offset | field |
|---|---|
| 0 | `$8D` |
| 1 | the address of the trap's entry in `TRPTBL` when a trap did it, 0 for `GOSUB` |
| 3 | `CURLIN`: the number of the line to resume in |
| 5 | the text pointer to resume at, the end of the `GOSUB` statement |

Whatever the statement had on the stack is dropped: the frame goes right under the one before it, and the stack starts anew below it.

**`FOR` frame, 25 bytes** (`FOR_FRAME`), made by `ex_for` ([basic/fat.asm](../basic/fat.asm)):

| offset | field |
|---|---|
| 0 | `$82` |
| 1 | the address of the variable's value: what `NEXT` compares |
| 3 | the comparison of variable and limit that ends the loop: 4 (greater) for a positive step, 1 (less) for a negative one, 0 (none) for `STEP 0` |
| 4 | the variable's type: 2, 4 or 8 |
| 5 | the step, 8 bytes; a `%` loop: nothing of use |
| 13 | the limit, 8 bytes; a `%` loop: the step at 17, the limit at 19 |
| 21 | `CURLIN` of the `FOR` |
| 23 | the text pointer of the loop body, the end of the `FOR` statement |

Step and limit are integers for a `%` loop, doubles for any other. `FOR` converts them once. It builds the frame from the top down while it reads the statement, as the references do ([forbuild_probe.out](../evidence/forbuild_probe.out)): the text pointer and the line, then the limit when it is worked out, then the step, and the first five bytes when all is well. The references have the same fields in the same places except for the values at 3 and 4 ([reference-stack-frames.md](archive/reference-stack-frames.md)).

Before it builds the frame, `ex_for` looks for an old one of the same statement: from `SAVSTK` up, as long as the frames are `FOR` frames, one whose field at 23 is the new loop's body. That frame and those below it go. So a loop left with `GOTO` and started again takes no more memory, as on the references ([foragain.out](../probes/basic/answers/foragain.out)).

**A nested `DEF FN` call** is no frame of this kind. It saves the running call's block, the published cells `PRMSTK` ($F6E4), `PRMLEN` ($F6E6) and the formals in `PARM1` ($F6E8), on the machine stack, and `PRMSTK` then holds the address of the saved copy. So a saved block is `[the next saved block:2][its length:2][the formals]`, and the string collector finds the strings in it. An error clears `PRMSTK` and `PRMLEN`; the blocks go with the stack. The references use the cells the same way ([fncall_probe.out](../evidence/fncall_probe.out)).

## 3. How `NEXT`, `RETURN` and `RESUME` search the frames

**`NEXT`** looks at the frames from `SAVSTK` up as long as they are `FOR` frames. A bare `NEXT` takes the first. A named `NEXT` compares the address of its variable's value, so `FOR A%` does not match `NEXT A`. When it finds its frame, the frames it passed are closed. A `GOSUB` frame or the zero word raises `NEXT without FOR` (ERR 1) and leaves the frames as they were. The list form `NEXT B,A` is [spec-basic-nxlist.md](archive/spec-basic-nxlist.md).

So a `NEXT` inside a subroutine cannot see a `FOR` opened before the `GOSUB`. Both references answer the same, measured on the VG-8020 and the CF-3300 with `x.nxgos`, `x.nxdeep` and `x.nxagain` in [basic_probe_ctlcross.py](../probes/basic/basic_probe_ctlcross.py); `x.retfor` pins the other direction.

When the `NEXT` matches, the loop either continues (the frame stays, the body's text pointer is resumed) or ends (the frame goes at once, and the statement after `NEXT`, or the next name of a list, runs).

**`RETURN`** (`ex_return`) passes over every `FOR` frame and drops it. If what follows is no `GOSUB` frame, ERR 3 `RETURN without GOSUB` is raised, before any argument is parsed. Otherwise the trap's entry the frame names, if any, is switched back on (section 4), the frame goes, and the program goes on where it says. `RETURN <line>` drops the frame the same way and then branches.

**`RESUME`**, `RESUME NEXT` and `RESUME <line>` never touch the frames. An error handled by `ON ERROR` keeps them standing, as on the references.

## 4. Leaving a trap handler without `RETURN`

The trap model is in [concepts/interrupts-and-traps.md](concepts/interrupts-and-traps.md). What matters here is the frame bookkeeping.

A dispatch fires an entry only when its state is exactly ON and a pending event is latched. It sets the entry to in service and pushes a `GOSUB` frame that names the entry (section 2). The handler's own `RETURN` is the one that finds that frame: `trap_return_check` switches the entry back to ON unless the handler changed its state, and re-raises the pending flag if an event latched during the handler.

If the handler is left any other way, by `GOTO` or by `RESUME <line>` (also when an error in the handler was trapped), then:

- the entry stays in service, so it never fires again;
- the `GOSUB` frame stays on the stack, 7 bytes per abandoned dispatch;
- `RESUME NEXT` landing on the handler's `RETURN` is not an abandonment: the trap is switched back on.

A later `... ON` statement turns the entry on again (in service to ON), but it does not remove the leaked frame, so the next abandoned dispatch leaks again. A later `RETURN` that reaches the newest leaked frame is taken as the trap's own: it re-enables the entry if it is still in service, and resumes where the trap interrupted the program.

This is measured on the VG-8020 and the CF-3300 with `ON INTERVAL`, which is the only self-firing trap, and zerobas agrees on every row ([basic_probe_trapsvc.py](../probes/basic/basic_probe_trapsvc.py)): `int.resume` and `int.goto` leave the trap dead, `int.resnext` keeps it alive, `int.six` completes nine leak-and-re-arm cycles. The `KEY`, `STRIG`, `SPRITE` and `STOP` traps share `check_traps`, `ct_find`, `set_state` and `trap_return_check` with `INTERVAL`, and nothing on the abandonment path depends on the trap index except the table lookup; that is a reading of the code, not a measurement for those four.

How deep it can go. Nothing counts abandoned dispatches; the leak ends when the memory is full (section 5). On the references twenty abandoned dispatches cost 24 frames of recursion depth; zerobas leaks the same way and is gated to a band, not to a rate (`d.ctl20` and `d.depth20` in [basic_probe_trapdepth.py](../probes/basic/basic_probe_trapdepth.py)). A handler that re-enables its own trap and then returns normally leaks nothing (`d.selfarm`, `9 0` on all three machines).

What clears it:

- `RUN`, `NEW`, `CLEAR` and `MAXFILES = n`: `clear_vars` calls `ctl_reset` and then `trap_init`, which disarms every trap. A killed trap cannot come back through a stale frame ([evidence/clrarm_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/clrarm_probe.py), measured on the VG-8020: an armed `ON INTERVAL` fires 0 times after `CLEAR`).
- Storing or deleting a program line drops the frames but not the trap table.
- `Out of memory` drops the frames and leaves entries in service.

## 5. Depth limits and the errors they raise

A frame is refused when fewer than 148 bytes (`FOR`, `FOR_ROOM`) or 132 (`GOSUB` and a trap, `GOSUB_ROOM`) are free between `STREND` and `SAVSTK`, the frame included. Both are the VG-8020's to the byte, at every depth tried (`make memedge-acceptance`). What is left below the frame is for the machine stack.

The reachable depth is therefore a property of the memory map: it falls with every variable and array (the floor `STREND` rises), with `CLEAR n`, with `MAXFILES`, and with a lowered `HIMEM`. The absolute depth is not gated, because the references cannot agree on it either; what is gated is the model (section 7).

Errors:

- **Out of memory (ERR 7)**, from `GOSUB`, `FOR`, a trap dispatch, an expression, `DIM`, a new variable, a nested `FN` or a refused `CLEAR` or `MAXFILES`, all through `out_of_memory` ([basic/main.asm](../basic/main.asm)). It drops every frame with `ctl_reset`, as the VG-8020 does: in the handler a `RETURN` is `RETURN without GOSUB` and a `NEXT` finds no frame. A typed `ERROR 7`, `Out of string space` and every other error keep the frames (`make memedge-acceptance`).
- **`NEXT without FOR` (ERR 1)** and **`RETURN without GOSUB` (ERR 3)**: section 3.
- No separate "stack overflow" error exists.

`FRE(0)` counts the frames as they stand. On the references 10 nested `GOSUB`s lower it by 70 bytes (7 per level, 25 per `FOR`), measured with [evidence/ctlfre_probe.py](https://github.com/andete/zerobas/blob/75c35e01842a6180e22e2458fbcb398c03a6f7dc/evidence/ctlfre_probe.py). Here `FRE(0)` is the stack pointer less `STREND`, as it is there, so each live frame lowers it by its size, and so does what an expression has waiting ([spec-basic-frelive.md](archive/spec-basic-frelive.md)).

Evaluator and `DEF FN` depth meet the frames only at the floor. Expression recursion runs on the same stack below them and is refused against `STREND + STK_EVAL_RESERVE` by `stk_guard`, as [spec-basic-deepexpr-guard.md](archive/spec-basic-deepexpr-guard.md) describes. A nested `DEF FN` call saves its block below `SP` (`ev_fn` in basic/deffn.asm) under the same reserve, and refuses with ERR 7. No separate nesting cap exists; unbounded `DEF FNA(X)=FNA(X)` ends in Out of memory.

## 6. The floor: `STREND`

`STREND` (`$F6C6`, published) is the first free byte above the variables and arrays. Whatever makes or erases a variable or an array stores it ([basic/varfind.asm](../basic/varfind.asm), [basic/vars.asm](../basic/vars.asm)), and `vars_reset` sets it when the program area moves, so a frame reads one word and nothing walks the arrays. `STKTOP` is the only other bound; it changes at `CLEAR`, `MAXFILES` and boot.

## 7. Gates

| target | what it holds |
|---|---|
| `make stackpool-acceptance` | the allocation model: depth responds to `CLEAR n` and `CLEAR n,addr`, linearly, and the references agree exactly with `HIMEM` pinned. A relation, never an absolute depth. |
| `make ctlcross-acceptance` | section 3's `NEXT` rows: all five agree between both references and zerobas |
| `make trapdepth-acceptance` | the reference leak rate, zerobas leaking inside a band, and the `d.selfarm` guard |
| `make trapsvc-acceptance` | section 4's rows, including `int.nest` (a `GOSUB` inside a handler must leave the handler's own return recognised); each two-window row's first number is an arming guard checked before any verdict |
| `make ctllim-acceptance` | section 6: each row drives the stack to its floor and counts changed cells, which must be zero, with a scalar-only row, an array row and a control row |
| `make dimedge-acceptance`, `make parennest-acceptance`, `make deffn-acceptance` | the stack-room edges and `DEF FN` depth against the VG-8020 |
| `make frames-acceptance` | sections 1 to 3: `SAVSTK`, `SP` and every frame's token, trap entry, line and place, at 35 points of seven programs, equal to the three references |
| `make unit-test` | [tests/test_traps.py](../tests/test_traps.py): a trap's dispatch and the frame it leaves, with no emulator |

The `trapsvc` gate is checked by cutting the code it guards ([evidence/trapsvc_calib.py@3934b4f4d](https://github.com/andete/zerobas/blob/3934b4f4d/evidence/trapsvc_calib.py)): cutting the in-service-to-ON value in `trap_return_check` reddens the rows that depend on the re-enable.
