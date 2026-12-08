; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sub/strheap.asm — the string heap engine, a sub-ROM page-0 tenant
; (docs/spec-basic-arrays-slice4a-string-heap.md §4/§5/§9). Own design from
; the spec and black-box measurement; no disassembly (sub/PROVENANCE.md).
;
; A compacting string heap sharing the low free RAM span with the array
; region: arrays grow UP from ARYTAB, the heap grows DOWN from the ceiling
; C = min(HIMEM,TXTMAX) via the sysvar FRETOP. The collision test is the single
; invariant ARYEND <= FRETOP, where ARYEND is the array region's own $0000
; terminator address, derived by a stride-walk from ARYTAB (as sub/arrays.asm's
; aal_walk does) and never stored. ARYTAB is the stored cell; the numeric-scalar region lies below
; it (docs/spec-basic-arrays-slice4b-scalar-reloc.md §2).
;
; Every string descriptor is a uniform 3-byte [len:1][ptr:2] triple: a `$`-var
; STRTAB slot's tail, a string array element, a temp-descriptor-stack entry.
; `ptr` points into the heap ([FRETOP,C)) or elsewhere (a token-stream literal,
; STRSCR, STR_EMPTY, FLD_DESC, a FIELDed variable's slice of its channel
; record). Only a ptr inside [FRETOP,C) makes a body a GC root candidate;
; anything else is stable and untouched by GC (spec §5.2). A length-0
; descriptor's ptr is by convention 0, so the len==0 check alone excludes it
; from root consideration. (`FIELD #1,0 AS A$` keeps a record pointer at length
; 0; harmless, since the len==0 check never reads it.)
;
; --- why a sub-ROM tenant ---
; heap_alloc and GC are pure-RAM pointer/memory operations like the array
; engine this file shares a ROM page with: no BIOS, low-region or main-ROM
; touch. It calls nothing outside this file except ary_stride (sub/arrays.asm,
; same page-0 image, so an in-page `call`). Dispatched through the subrom_call
; ABI (IX=SUBROM_ENTRY_BASE_P0+3*SUBROM_IDX_STRHEAP) with args/results in the
; SH_* param block (basic/sysvars.inc). heap_alloc/strheap_gc are also plain
; in-page subroutines: sub/arrays.asm's aeng_copy_str and ary_alloc's
; GC-before-OOM retry call them directly.
;
; --- GC: sort-then-sweep (spec §5) ---
; The reference collector is O(n^2): it rescans all descriptors for the highest
; unmoved body, once per body. Here the live-body root descriptors are
; enumerated into a transient buffer, sorted by heap address (in-place shell
; sort, Knuth 3k+1 gaps, O(n^1.5)), and one address-ordered sweep moves each
; body once. GC changes only timing, never a program's results. No permanent
; RAM.
;
; The 2N-byte sort buffer lives in the variable free area above ARYEND, under
; the stack (see strheap_gc). When it does not fit, gc_slow does an in-place
; O(n^2) selection compaction that needs no buffer.


; --- strheap_engine: the tenant entry point (SUBROM_IDX_STRHEAP) -----------
; Reads SH_OP and dispatches. op=0 (ALLOC): SH_LEN -> SH_PTR (or SH_ERR=1 on
; OOM). op=1 (GC): unconditional compaction; SH_PTR := the new FRETOP;
; SH_ERR always 0 (an empty heap compacts to a no-op).
; op=2 (APPEND, the concat accumulator step): SH_DEST = accumulator temp R,
; SH_SRC = the operand to append -> R := R + operand in place (clamped 255);
; SH_ERR = 0 ok / 1 = heap OOM (R unchanged).
; op=3 (TEMP_ALLOC): SH_LEN = length -> SH_PTR = the new slot, SH_PTR2 = the
; body address to fill; SH_ERR as op=2.
; op=4 (SNAPSHOT): SH_SRC = source descriptor address -> SH_PTR = the new slot
; (an owned copy); SH_ERR as op=2 (no SH_PTR2: the copy happens tenant-side).
; op=5 (SLICE): SH_SRC = a temp-descriptor-stack entry address (already
; uniquely owned), SH_START/SH_COUNT = the 0-based start/count to keep of its
; current body (pre-validated by the caller: start+count <= length,
; count <= STRMAX). Keeps those bytes within the same body (no realloc) and
; sets the descriptor's length to count. No result value; SH_ERR always 0.
; Clobbers everything (tenant convention).
; Evidence: tools/check_tenant_closure.py.
strheap_engine:
                ; Interrupts stay live for every op. sr_slot enters tenants under DI,
                ; and a GC or long copy under DI would miss VBLANKs (TIME drifts,
                ; typed keys are lost). This is a page-0 tenant, so an IRQ takes the
                ; $0038 trampoline (sub/sub.asm) back to the BIOS ISR, which touches
                ; only the PSG, the PLAY queues, KEYBUF and trap flags, never a
                ; string body or descriptor; every SP frame below is reserved under
                ; SP, as an IRQ needs. Trampoline contract
                ; (docs/spec-basic-subrom-trampoline.md §2.2): EI after entry, DI
                ; before ret, so CALSLT's slot transitions stay interrupts-off;
                ; hence the call.
                ; Evidence: scratchpad/gcdi_before.out.
                ei
                call    she_dispatch
                di
                ret
she_dispatch:
                ; Jump table on SH_OP. No handler reads HL / DE / BC on entry (each
                ; loads its arguments from the block), so clobbering them is free.
                ; Main writes ops 0..22 only; there is no range check.
                push    hl
                pop     iy                  ; IY = the parameter block (sh_go's HL)
                ld      a,(iy+SHB_OP)
                add     a,a
                ld      l,a
                ld      h,0
                ld      de,she_table
                add     hl,de
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a
                ; HL = she_table[op]
                ; z80flow: table she_table 23
                jp      (hl)
she_table:
                dw      she_alloc           ; 0  ALLOC
                dw      she_gc              ; 1  GC
                dw      sh_append           ; 2  APPEND: R += Tk, in place
                dw      she_temp_alloc      ; 3  TEMP_ALLOC
                dw      she_snapshot        ; 4  SNAPSHOT
                dw      she_slice_op        ; 5  SLICE
                dw      sh_hex_build        ; 6  HEX$
                dw      sh_oct_build        ; 7  OCT$
                dw      sh_fill             ; 8  FILL (STRING$ / SPACE$ / CHR$)
                dw      sh_mid_store        ; 9  MID$()= (sets SH_ERR: 0 ok / 3 range)
                dw      she_cmp_op          ; 10 CMP
                dw      she_instr_op        ; 11 INSTR
                dw      sh_var_store        ; 12 VAR_STORE (sets SH_ERR: 0 ok / 1 OOM)
                dw      sh_val_parse        ; 13 VAL
                dw      sh_bin_build        ; 14 BIN$ (op 8 is sh_fill, hence 14)
                dw      sh_free_gap         ; 15 FRE
    IF CLEARPOOL
                dw      she_snap_keep       ; 16 SNAPSHOT unless the source is already a temp
                dw      sh_free_vars        ; 17 FRE(n): free variable space
                dw      sh_chan_addr        ; 18 file-channel block address
                dw      sh_val_scr          ; 19 VAL-parse the STRSCR field
                dw      sh_ctl_reset        ; 20 derive the pool's top
                dw      she_snap_slice      ; 21 a slice's source
                dw      sh_append           ; 22 APPEND, a later `+` of a chain
    ENDIF
; --- the parameter block -----------------------------------------------------
; basic/str-engine.asm's `sh_go` pushes BC, DE, HL and then a word whose high
; byte is the op and low byte the caller's L, and passes the block's address in
; HL; the tenant keeps it in IY for the whole op. One slot per cell, for every
; op (cells that share a slot are never live in the same op):
;   +0 LEN (the caller's L)          +1 OP in, ERR out (sh_go's A)
;   +2 SRC in / PTR out (HL)         +4 DEST / PTR2 / FILLBYTE (DE)
;   +6 NUM / P (BC)                  +8 sh_go's return address
;   +10 START, +11 COUNT (pushed by the caller before `call sh_go`: ops 5 and 9)
; VAL (ops 13 / 19) puts its int result at +4 and its type at +6, and CMP (op
; 10) its relation bits in the ERR slot.
; IY is the block: heap_alloc saves it around its own frame, INSTR around b$.
SHB_LEN         equ     0
SHB_OP          equ     1
SHB_ERR         equ     1
SHB_SRC         equ     2
SHB_PTR         equ     2
SHB_DEST        equ     4
SHB_PTR2        equ     4
SHB_FILLBYTE    equ     4
SHB_NUM         equ     6
SHB_P           equ     6
SHB_START       equ     10
SHB_COUNT       equ     11
SHB_VINT        equ     4
SHB_VTYPE       equ     6
; she_src / she_dest / she_putp: HL <- SRC, HL <- DEST, PTR <- HL. Flags and every other register kept.
she_src:
                ld      l,(iy+SHB_SRC)
                ld      h,(iy+SHB_SRC+1)
                ret
she_dest:
                ld      l,(iy+SHB_DEST)
                ld      h,(iy+SHB_DEST+1)
                ret
; she_out: HL <- APPEND's result descriptor, blk+6. It is R itself for an
; operand-1 temp; for a variable left operand R (blk+4) is the variable, read
; only, and the result goes into the expression's own slot.
she_out:
                ld      l,(iy+SHB_NUM)
                ld      h,(iy+SHB_NUM+1)
                ret
she_putp:
                ld      (iy+SHB_PTR),l
                ld      (iy+SHB_PTR+1),h
                ret
she_instr_op:
                push    iy                  ; the search takes IY for b$
                call    sh_instr_search     ; HL = the position
                pop     iy
                jr      she_put0            ; SH_PTR = HL, SH_ERR = 0
she_cmp_op:
                call    she_dest
                ex      de,hl               ; DE = rhs
                call    she_src             ; HL = lhs
                call    sh_cmp_bits
                ld      (iy+SHB_ERR),a      ; A = relation bits 1/2/4
                ; Both operands are consumed (the answer is a number). Pop the right
                ; (newer) then the left, each only if it is on top, so
                ; `X=(MID$(A$,1)="X")+...` does not hold two temps per compare.
                call    she_dest
                call    sh_pop_top
                call    she_src
                jp      sh_pop_top
she_slice_op:
                call    she_slice
                xor     a
                jr      she_seterr_ret
; she_seterr_ret: the shared `ld (iy+SHB_ERR),a / ret` tail; jump here.
; she_ldhl_ix12 / she_sthl_ix12: HL <- / -> (ix+12..13), whatever frame IX is on.
; `ld` touches no flag; the call's 2 B go below SP, as an IRQ's do.
she_ldhl_ix12:
                ld      l,(ix+12)
                ld      h,(ix+13)
                ret
she_sthl_ix12:
                ld      (ix+12),l
                ld      (ix+13),h
                ret
she_seterr_ret:
                ld      (iy+SHB_ERR),a
                ret
she_gc:
                call    strheap_gc
                ld      hl,(FRETOP)
                jr      she_put0            ; SH_PTR = FRETOP, SH_ERR = 0
she_alloc:
                ld      a,(iy+SHB_LEN)
                call    heap_alloc          ; -> CF+HL=ptr / CF clear=OOM
                jr      nc,she_oom
she_put0:
                call    she_putp
                xor     a
                jr      she_seterr_ret
she_oom:
                ld      a,1
                jr      she_seterr_ret

; she_temp_alloc / she_snapshot: ops 3/4. Both build on sh_temp_push_alloc
; (below, shared with sh_append), which returns the error code in B.
she_temp_alloc:
                ld      a,(iy+SHB_LEN)
                call    sh_temp_push_alloc  ; CF clear=overflow(A=2) / CF set:B=err(0/1)
                jr      nc,she_ta_full
                call    she_putp
                ld      (iy+SHB_PTR2),e
                ld      (iy+SHB_PTR2+1),d
                ld      a,b                 ; err code (0 ok / 1 heap OOM): read B,
                jr      she_seterr_ret      ; not the neutralised slot
she_ta_full:
                ld      a,2
                jr      she_seterr_ret

    IF CLEARPOOL
; --- sh_src_is_temp: CF set iff (SH_SRC) is a temp-descriptor-stack entry ----
; i.e. lies in [TEMPPOOL, TEMPBASE). A temp entry is uniquely owned (nothing
; else holds its body), at a fixed address (the array-region shift only touches
; [ARYTAB,ARYEND)) and an enumerated GC root (sg_walk_temps).
; Clobbers A,D,E,H,L.
sh_src_is_temp:
                call    she_src
                ; fall through
; --- sh_hl_is_temp: the same test on an arbitrary HL, HL preserved. ---------
; Used by sub/arrays.asm's aeng_copy_str, on (STRPTR).
sh_hl_is_temp:
                push    hl
                ld      de,TEMPPOOL
                or      a
                sbc     hl,de
                pop     hl                  ; (pop does not touch flags)
                jr      c,sit_no            ; below the pool -> not a temp
                push    hl
                ld      de,TEMPBASE
                or      a
                sbc     hl,de
                pop     hl
                ret     c                   ; in [TEMPPOOL,TEMPBASE) -> CF set
sit_no:
                or      a                   ; CF clear
                ret

; --- she_snap_keep: op=16, snapshot unless the source is already a temp ---
; basic/vars.asm str_set_key snapshots its source before allocating the target,
; because an array-element or RVDESC descriptor goes stale across the region
; shift and the collision GC (spec-basic-arrays-slice4c §6/Q1).
; A temp-stack source is uniquely owned and fixed,
; so it needs no copy; copying it would only add a redundant body to the pool's
; peak use (with `CLEAR n` sizing the pool, `A$=STRING$(100,"A")` would peak at
; 300 bytes instead of 100). sh_var_store's adoption of a temp body completes
; the saving.
she_snap_keep:
                call    sh_src_is_temp
                jr      nc,she_snapshot     ; not a temp -> the real snapshot
she_snap_asis:                              ; the source is the owned temp and the
                xor     a                   ; PTR slot is the SRC slot: only
                jr      she_seterr_ret      ; ERR to write

; --- she_snap_slice: op=21, a slice's source -------------------------------
; (The VG-8020 has room for this case.) A scalar variable's descriptor is kept as is: it is
; stable for the statement
; (new scalars are appended; only the array region shifts) and the GC keeps its
; ptr current, so she_slice allocates just the result and copies from it. An
; array element's descriptor moves on that shift but its distance from ARYTAB
; does not, so it gets an OFFSET TEMP: a pushed slot [len][element - ARYTAB]
; with no body. A real temp's ptr is a heap body (>= $8000) or 0 with len 0,
; and the offset is below $8000: bit 15 is the tag she_slice reads, and the
; GC's range test already skips it (ptr < FRETOP). Main reads only the len
; byte, which is the element's. Anything else (an RVDESC or STRSCR, scratch the
; next sub-expression can clobber) takes op 16's rule. Concatenation and
; comparison stay on op 16: concat appends into its accumulator in place,
; which must never be a variable.
she_snap_slice:
                call    she_src
                ld      de,(VARTAB)
                or      a
                sbc     hl,de
                jr      c,she_snap_keep     ; below the scalars -> op 16's rule
                call    she_src
                ld      de,(ARYTAB)
                or      a
                sbc     hl,de
                jr      c,she_snap_asis     ; a scalar: stable, keep it
                ex      de,hl               ; DE = element - ARYTAB
                call    she_src
                ld      bc,(STREND)
                or      a
                sbc     hl,bc
                jr      nc,she_snap_keep    ; past the arrays -> op 16's rule
                push    de                  ; [ofs]
                xor     a
                call    sh_temp_push_alloc  ; a bodiless slot; CF clear = overflow
                pop     de                  ; DE = ofs (pop keeps CF)
                jr      nc,sss_full         ; A = 2
                ld      c,(iy+SHB_SRC)      ; SRC first: PTR shares its slot
                ld      b,(iy+SHB_SRC+1)
                call    she_putp
                ld      a,(bc)
                ld      (hl),a              ; slot.len = the element's
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; slot.ptr = the offset (bit 15 clear)
                xor     a
sss_full:
                jp      she_seterr_ret
    ENDIF

she_snapshot:
                call    she_src
                ld      a,(hl)              ; source length
                push    hl                  ; [source descriptor]
                call    sh_temp_push_alloc  ; CF clear=overflow / CF set:B=err,DE=body
                jr      nc,she_sn_full
                call    she_putp            ; slot
                ld      a,b
                ld      (iy+SHB_ERR),a      ; err (0 ok / 1 heap OOM)
                or      a
                pop     hl                  ; HL = source descriptor
                                            ; (pop keeps the flags)
                ret     nz                  ; heap OOM -> no body to copy (DE=0)
                ; success: DE = body (nonzero). Copy source -> body.
                jp      str_body_copy       ; HL=source desc, DE=body
she_sn_full:
                pop     hl                  ; discard the source descriptor
                jr      she_ta_full         ; SH_ERR = 2

; she_slice: op 5. SH_SRC = a temp descriptor, SH_START/SH_COUNT = 0-based
; start/count of its current body to keep (pre-validated by the caller). Moves
; those bytes to the high end of the same uniquely-owned body, advances ptr past
; the trimmed prefix and sets the descriptor's length to SH_COUNT.
; Clobbers A, B, C, D, E, H, L.
she_slice:
    IF CLEARPOOL
                call    sh_src_is_temp
                jr      nc,she_slice_new    ; a kept scalar source
                inc     hl
                inc     hl
                bit     7,(hl)
                jr      z,she_slice_ofs     ; ptr < $8000: an array offset temp
    ENDIF
                ; The kept bytes go to the body's high end, so the trimmed prefix is
                ; what sits at the heap's edge, and a body at the edge (FRETOP) gives
                ; it back at once: `A$=MID$("ABCDEF",2,3)` holds 3 B, not 6.
                ; Evidence: scratchpad/strtemp_probe.py.
                call    she_src
                ld      c,(iy+SHB_START)       ; C = start, B = count
                ld      b,(iy+SHB_START+1)
                ld      a,(hl)              ; A = the body's length
                ld      (hl),b              ; temp.len := count
                inc     b
                dec     b
                ret     z                   ; count 0 -> empty, done
                sub     b                   ; A = shift = length - count
                ret     z                   ; nothing trimmed (start 0)
                inc     hl
                push    hl                  ; [&ptr]
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = body
                ld      hl,(FRETOP)
                or      a
                sbc     hl,de               ; Z iff the body is the heap's edge
                ld      l,a
                ld      h,0
                add     hl,de               ; HL = new ptr = body + shift (Z kept)
                jr      nz,ss_inner
                ld      (FRETOP),hl         ; the prefix is free space again
ss_inner:
                ex      (sp),hl             ; [new ptr], HL = &ptr
                pop     de                  ; DE = new ptr
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; temp.ptr = new ptr
                sub     c                   ; A = bytes trimmed off the END
                ret     z                   ; none: the kept bytes end the body
                ld      h,d
                ld      l,e
                ld      c,b
                ld      b,0                 ; BC = count
                add     hl,bc
                dec     hl
                ld      d,h
                ld      e,l                 ; DE = the destination's last byte
                push    bc
                ld      c,a
                ld      b,0
                or      a
                sbc     hl,bc               ; HL = the source's last byte
                pop     bc
                lddr                        ; dst > src and they overlap: from the top
                ret
    IF CLEARPOOL
; she_slice_new: the source is a scalar variable op 21 kept (not a temp).
; Allocate only the result as a new temp, then copy from the source's current
; body, re-read after the alloc, which may have collected and moved it. The
; result becomes STRPTR. An overflow or OOM is a pending error (first error
; wins), raised at the statement boundary before the value is used.
she_slice_new:
                ld      a,(iy+SHB_COUNT)
                call    sh_temp_push_alloc  ; CF clear = no slot; CF set: B=err,
                jr      nc,ssn_full         ; HL = slot, DE = body
                ld      (STRPTR),hl         ; the result (a [0][0] slot on OOM)
                ld      a,b
                or      a
                ld      a,FPERR_STROOM
                jr      nz,ssn_err          ; heap OOM
                ld      a,d
                or      e
                ret     z                   ; count 0 -> the empty string, done
                push    de                  ; [body]
                call    she_src
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = the source's body, NOW
                ld      l,(iy+SHB_START)
                ld      h,0
                add     hl,de               ; HL = source + start
                pop     de                  ; DE = the new body
                ld      c,(iy+SHB_COUNT)    ; (A is dead: she_slice_op zeroes it)
                ld      b,0
                ldir
                ret
; she_slice_ofs: the source is an offset temp op 21 pushed for an array
; element. Allocate the result's body, then find the element again (ARYTAB +
; offset: the GC may have moved its body, never its offset) and copy; the slot
; becomes the result. During the alloc the slot is [len][offset], which the
; GC's range test skips. A real empty temp ([0][0]) lands here too, with
; count 0.
she_slice_ofs:
                ld      a,(iy+SHB_COUNT)
                or      a
                jr      z,sso_empty
                call    heap_alloc          ; A = count -> CF+HL = body / CF clear = OOM
                jr      nc,sso_oom
                ex      de,hl               ; DE = the new body
                call    she_src
                inc     hl
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = offset
                ld      hl,(ARYTAB)
                add     hl,bc               ; HL = the element's descriptor, NOW
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; HL = its body, NOW
                ld      c,(iy+SHB_START)
                ld      b,0
                add     hl,bc               ; HL = source + start
                push    de                  ; [body]
                ld      a,(iy+SHB_COUNT)
                ld      c,a
                ldir
                pop     de                  ; DE = body
                call    she_src
                ld      (hl),a              ; slot.len = count (A still = count)
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; slot.ptr = body
                ret
sso_oom:
                ld      a,FPERR_STROOM
                call    ssn_err             ; pending, first error wins
sso_empty:
                call    she_src
                xor     a
                ld      (hl),a
                inc     hl
                ld      (hl),a
                inc     hl
                ld      (hl),a              ; slot = [0][0], the empty string
                ret
ssn_full:
                ld      a,9                 ; String formula too complex
ssn_err:
                ld      b,a
                ld      a,(FPERR)
                or      a
                ret     nz                  ; first error wins
                ld      a,b
                ld      (FPERR),a
                ret
    ENDIF

; --- strheap_floor: -> HL = the string pool's low boundary ------------------
; MEMSIZ - POOLSIZE (docs/spec-basic-clearpool.md §3). The pool is
; [floor, MEMSIZ); everything below the floor belongs to variables and arrays.
;
; Derived, never stored: every input lives in RAM, so `CLEAR ,himem` (which
; moves the ceiling and never touches POOLSIZE) is picked up on its own.
;
; The clamp is needed: HIMEM is user-settable (`CLEAR 500,&H9000`), so a
; ceiling below the requested pool is expressible. A wrapped subtraction would
; put the floor above the ceiling and hand out bodies over the top of RAM;
; answering 0 makes every allocation fail with ERR 14.
; Clobbers A,B,C,D,E,H,L.
strheap_floor:
                call    strheap_memsiz      ; HL = MEMSIZ, the pool's top
                ld      de,(POOLSIZE)
                or      a
                sbc     hl,de
                ret     nc
svc_under:                                  ; (strheap_memsiz's under-run lands here too)
                ld      hl,0                ; pool larger than the whole map
                ret

; --- strheap_ctllim: CTLLIM := ARYEND+2, the control pool's collision floor -
; The pool descends from CTLTOP and is full when its frontier would reach the
; first byte the variable/array region does not own. ARYEND comes from walking
; the array chain, which only the sub-ROM can do, and a `subrom_call` on the
; push path is not affordable (`FOR I=1 TO 1000:GOSUB 100:NEXT` pushes a
; thousand times).
;
; This is a stored derivation, so it goes stale unless it has one definition
; (here) and is refreshed everywhere the region's end can move: both allocator
; success paths (scv_ceil_fits, aal's descriptor tail) and sh_ctl_reset. A path
; that grows the region without refreshing it leaves CTLLIM stale-low, the
; dangerous direction: the pool could overwrite live variables. See
; docs/spec-basic-trapsvc.md §17.
; Clobbers A,B,C,D,E,H,L (strheap_aryend's).
strheap_ctllim:
                call    strheap_aryend      ; HL = ARYEND (the live $0000 terminator)
                ld      (STREND),hl         ; STREND is published as exactly ARYEND
                inc     hl
                inc     hl                  ; +2: past the live 2-byte sentinel, the
                ld      (CTLLIM),hl         ; first byte the region does not own
                ret

; --- strheap_varceil: -> HL = the variable/array region's ceiling ----------
; = strheap_floor() = STKTOP. Memory, top down:
;
;   [PRGEND+2 .. varceil) variables+arrays | [STKTOP .. MEMSIZ) string pool
;   | 2 B | [MEMSIZ+2 = FILTAB .. C) FILTAB's table + FCB #0..#MAXF
;
; The channel table sits above the string pool, so `MAXFILES=n` costs
; n*FCH_CTXSZ of FRE(0) and leaves FRE("") alone, as the CF-3300 does (characterization §2: the
; 267 B/channel ladder; §5: the string pool reads 200 at MAXFILES 0 and 8 alike).
;
; Derived, never stored: MAXF, POOLSIZE and HIMEM all live in RAM, so every
; derivation is current and no hook is needed at CLEAR / MAXFILES / boot.
; strheap_floor's clamp applies: answering 0 makes every allocation fail
; rather than wrapping the ceiling above the pool.
; Clobbers A,B,C,D,E,H,L. Preserves IX/IY (both array callers rely on IY).
strheap_varceil:
                call    strheap_floor       ; HL = the pool's floor = STKTOP
svc_ctl:
                ; Control frames descend from this same ceiling, so the variable and
                ; array region may only grow up to the pool's live frontier CSP, not
                ; to the empty pool's top. Without this a deep recursion and a fresh
                ; `DIM` would overwrite each other; the pool's own check (ctl_alloc
                ; against CTLLIM) covers only one side. CSP == CTLTOP when the pool
                ; is empty, so this costs nothing at rest.
                ; It must not fire before the pool is initialised: CSP is not valid
                ; until clear_vars has run sh_ctl_reset (cold boot, before any array
                ; can exist), so a zero CSP is treated as "unchanged".
                ld      de,(CSP)
                ld      a,d
                or      e
                ret     z                   ; CSP not initialised yet -> unchanged
                ; No stack reserve here, deliberately: CTL_STACK_MARGIN must be kept
                ; clear below the frontier, but this routine is also the pool's top
                ; (`CTLTOP`, basic/program.asm) and the source of the program-text
                ; store ceiling `SL_CEIL`, so a reserve taken here would move the
                ; whole map. The reserve is taken at the two array-growth consumers
                ; in sub/arrays.asm.
                push    hl
                or      a
                sbc     hl,de
                pop     hl
                ret     c                   ; ceiling already below CSP -> unchanged
                ex      de,hl               ; CSP is the lower of the two
                ret

; --- strheap_memsiz: -> HL = MEMSIZ, the string pool's top -------------------
; Layout, top down, as measured on the VG-8020: the ceiling C = min(HIMEM,TXTCEIL), then the file area
; [MEMSIZ+2, C) (FILTAB's pointer table, 2 B a channel #0 included, and FCB
; #0 .. #MAXFILES; FCH_CTXSZ = 267 B a channel in all), then the string pool
; [MEMSIZ - POOLSIZE, MEMSIZ), then the variables. So
; MEMSIZ = C - (MAXF+1)*FCH_CTXSZ - 2, FILTAB = MEMSIZ + 2, and STKTOP = the
; pool's floor (strheap_floor).
; Derived, never stored: sh_ctl_reset publishes the STKTOP cell and
; heap_reset (basic/str-engine.asm) the rest (MEMSIZ / FRETOP / FILTAB /
; NULBUF) from it at every clear_vars (boot, RUN, NEW, CLEAR, MAXFILES).
; The clamp: a file area that does not fit under C answers 0 (svc_under), and
; so does the floor under it, so every allocation then fails honestly.
; Clobbers A,B,C,D,E,H,L. Preserves IX/IY.
strheap_memsiz:
                call    strheap_ceiling     ; HL = C
                ld      a,(MAXF)
                inc     a                   ; MAXFILES + 1 blocks: #0 is reserved
                                            ; at every MAXFILES, 0 included
                                            ; Evidence: scratchpad/fcb0_run.out.
                ld      b,a
                ld      de,-FCH_CTXSZ       ; one channel's block
smz_lp:
                add     hl,de               ; CF set iff no borrow (HL >= block)
                jr      nc,svc_under
                djnz    smz_lp
                dec     hl
                dec     hl                  ; the 2 B between MEMSIZ and FILTAB
                ret

; --- heap_alloc: A=len(0..255) -> CF set+HL=body ptr / CF clear=OOM --------
; A bump allocator on the downward frontier FRETOP (spec §4). The collision
; floor is the pool floor (strheap_floor), so failure is `Out of string space`
; (ERR 14; the main-ROM glue maps SH_ERR=1 to FPERR_STROOM), not
; `Out of memory`.
;
; The GC retry is live here: FRETOP, the heap's own frontier, moves up when GC
; reclaims dead bodies, so a retry can turn an apparent overflow into success
; (`CLEAR 500 : A$=STRING$(100,"A") : A$="B"` reads 499). The array ceilings
; (scv_ceil_try / aal_ceil_try in sub/arrays.asm) are the floor, which GC
; cannot move, so their retries buy nothing.
;
; Own scratch frame on the stack (IY-addressed, 4 bytes: LEN(1)/FLOOR(2)/
; RETRIED(1)), the sub/arrays.asm convention. Clobbers A,B,C,D,E,H,L; IY is
; saved around the frame.
heap_alloc:
                or      a                   ; len 0 needs no storage: ptr 0
                jr      nz,ha_real          ; (the len-0 => ptr-0 convention),
                ld      hl,0                ; no frame, no FRETOP change
                scf
                ret
ha_real:
                push    iy                  ; IY is the op's block
                dec     sp
                dec     sp
                dec     sp
                dec     sp                  ; reserve a 4-byte scratch frame
                ld      iy,0
                add     iy,sp
                ld      (iy+0),a            ; LEN
                xor     a
                ld      (iy+3),a            ; RETRIED = 0
    IF CLEARPOOL
                call    strheap_floor       ; -> HL = the pool floor
    ELSE
                call    strheap_aryend      ; -> HL = ARYEND
    ENDIF
                ld      (iy+1),l
                ld      (iy+2),h
ha_attempt:
                ld      hl,(FRETOP)
                ld      e,(iy+0)
                ld      d,0                 ; DE = LEN
                or      a
                sbc     hl,de               ; HL = candidate = FRETOP - LEN
                ld      e,(iy+1)
                ld      d,(iy+2)            ; DE = the floor
    IF CLEARPOOL
                                            ; The pool floor is an address the pool
                                            ; owns, so there is no +2 here: `CLEAR 100`
                                            ; then a 100-byte string lands exactly on
                                            ; it and leaves FRE("") = 0.
    ELSE
                inc     de
                inc     de                  ; DE = ARYEND+2: ARYEND is the live
                                            ; $0000 sentinel; the body must start above
    ENDIF
                push    hl                  ; guard candidate
                or      a
                sbc     hl,de               ; HL = candidate - floor
                pop     hl                  ; HL = candidate (restored)
                jr      nc,ha_ok            ; candidate >= floor -> fits
                ; collision: already retried once?
                ld      a,(iy+3)
                or      a
                jr      nz,ha_oom
                ld      a,1
                ld      (iy+3),a
                call    strheap_gc          ; recompute FRETOP (GC never touches
                                            ; array data)
                jr      ha_attempt
ha_ok:
                ld      (FRETOP),hl
                scf                         ; CF set: allocated
ha_oom:                                     ; (from `jr nz,ha_oom`: CF already clear)
                inc     sp
                inc     sp
                inc     sp
                inc     sp                  ; deallocate the 4-byte frame
                pop     iy                  ; (INC SP / POP: no flag effect)
                ret

; --- strheap_aryend: -> HL = ARYEND, the array region's $0000 terminator ------
; Walked fresh from ARYTAB with the co-resident ary_stride (sub/arrays.asm), as
; aal_walk / ary_find do. Never stored; O(number of arrays).
; Clobbers A,D,E,H,L.
strheap_aryend:
                ld      hl,(ARYTAB)         ; HL = ARYBASE, the stored cell ARYTAB
sae_walk:
                ld      a,(hl)
                or      a
                ret     z                   ; HL = ARYEND (the terminator)
                call    ary_stride          ; HL(preserved) -> DE=stride
                add     hl,de
                jr      sae_walk

; --- strheap_ceiling: -> HL = C = min(HIMEM,TXTMAX) -------------------------
; The heap's fixed upper bound: strings compact tight against it, never
; against the moving FRETOP. A small duplicate of the ceiling calc in
; sub/arrays.asm; the two read different things (this is the absolute ceiling,
; arrays' own is the heap's low boundary), so sharing code buys nothing.
; Clobbers A,B,C,H,L.
strheap_ceiling:
                ld      hl,(HIMEM)
                ld      a,h
                or      l
                jr      z,shc_txtmax
                push    hl
                ld      bc,(TXTCEIL)        ; boot's ceiling, not the constant
                or      a
                sbc     hl,bc
                pop     hl
                jr      c,shc_have          ; HIMEM<TXTCEIL -> ceiling=HIMEM
shc_txtmax:
                ld      hl,(TXTCEIL)
shc_have:
                ret

; --- strheap_gc: O(n^1.5) sort-then-sweep compaction (spec §5) --------------
; Enumerate the live heap-body root descriptors into a transient buffer, sort
; them by heap address (in-place shell sort, Knuth (3k+1) gaps), then do one
; address-ordered compaction sweep. Descriptors carry no per-body header, so
; location/length live only in the owning descriptor throughout.
;
; Value-copy semantics give every live string its own body (str_set_key,
; aeng_copy_str and snapshot all copy), so the root ptrs are distinct and the
; sweep moves each body exactly once. A non-heap ptr (literal, STR_EMPTY,
; RVDESC over STRSCR, FLD_DESC, a FIELDed variable's pointer into its channel
; block) lies outside [OLD_FRETOP,C), is skipped by the range test and is never
; a root (§5.2).
;
; Own scratch frame on the stack (IX-addressed, 22 bytes); the 2N-byte
; descriptor-address sort buffer is in the variable free area (Phase C):
;   +0 OLD_FRETOP  +2 CEIL(C)  +4 N  +6 BASE  +8 DEST  +10 GAP2/CURSOR
;   +12 P  +14 Q  +16 GAP(elem)  +18 TMP(descaddr)  +20 MODE(1)
; (+10 doubles as the FILL cursor during enumeration and gap*2 during sort;
;  +12/+14 double as the array-walk's ARR_CUR/ARR_END during enumeration and
;  the sort's outer/inner pointers afterward, never overlapping in time.)
; Clobbers A,B,C,D,E,H,L,IX. Preserves IY, which is load-bearing: heap_alloc
; holds its retry flag in (iy+3) across its call to strheap_gc, and ary_alloc
; likewise relies on IY surviving the GC.
strheap_gc:
                ld      hl,-22
                add     hl,sp
                ld      sp,hl               ; reserve the 22-byte frame
                push    hl
                pop     ix                  ; IX = frame base
                ld      hl,(FRETOP)
                ld      (ix+0),l
                ld      (ix+1),h            ; OLD_FRETOP
                call    strheap_memsiz      ; HL = C, the pool's top: MEMSIZ
                ld      (ix+2),l
                ld      (ix+3),h            ; CEIL = C
                ld      (ix+8),l
                ld      (ix+9),h            ; DEST = C (compact tight against C)
                ; --- Phase B: count in-range roots -> N (+4) ---
                xor     a
                ld      (ix+4),a
                ld      (ix+5),a            ; N = 0
                ld      (ix+20),a           ; MODE = 0 (count)
                call    sg_walk
                ; N==0 (empty heap) -> FRETOP = C, nothing to move.
                ld      a,(ix+4)
                or      (ix+5)
                jr      z,sg_finish
                ; --- Phase C: the sort buffer (2N B) --------------------------
                ; The array goes in the variable free area [ARYEND+2, SP): the stack
                ; descends from the pool frontier toward the arrays, so the bottom of
                ; that gap is idle during a collection. It needs 2N B plus
                ; CTL_STACK_MARGIN of headroom under the live SP; failing that,
                ; gc_slow (in-place O(n^2), no buffer). sg_shellsort is 16-bit
                ; throughout, so N has no cap. The base is the live ARYEND (the array
                ; walk), not CTLLIM: a stored derivation could be stale
                ; mid-allocation, and a stale floor would put the buffer on the
                ; arrays.
                call    strheap_aryend      ; HL = ARYEND (preserves IX, the frame)
                inc     hl
                inc     hl                  ; HL = the first free byte above them
                push    hl                  ; [base]
                ld      l,(ix+4)
                ld      h,(ix+5)
                add     hl,hl               ; 2N
                pop     de
                push    de                  ; DE = base   [base]
                add     hl,de               ; the array's end
                jr      c,gc_nobuf
                ld      de,CTL_STACK_MARGIN
                add     hl,de               ; ...plus the stack's headroom
                jr      c,gc_nobuf
                ex      de,hl               ; DE = end + margin
                ld      hl,0
                add     hl,sp               ; HL = SP (one word low: conservative)
                or      a
                sbc     hl,de
                jr      c,gc_nobuf          ; SP below end+margin -> no room
                pop     hl                  ; HL = base   [ ]
                ld      (ix+6),l
                ld      (ix+7),h            ; BASE = the free area's bottom
                ld      (ix+10),l
                ld      (ix+11),h           ; CURSOR = BASE (for the fill walk)
                ; --- Phase D: fill the buffer with the root descriptor addrs ---
                ld      a,1
                ld      (ix+20),a           ; MODE = 1 (fill)
                call    sg_walk
                ; --- Phase E: shell-sort the buffer ascending by ptr key ---
                call    sg_shellsort
                ; --- Phase F: sweep, highest ptr first (descending) ---
                ; P walks the sorted array from the LAST element down to BASE.
                ld      l,(ix+4)
                ld      h,(ix+5)
                dec     hl                  ; N-1
                add     hl,hl               ; 2*(N-1) (byte offset of last element)
                ld      e,(ix+6)
                ld      d,(ix+7)            ; DE = BASE
                add     hl,de               ; HL = &SRC[N-1]
sg_sweep:
                push    hl                  ; P (on the stack: sg_move_one keeps it balanced)
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = descaddr = SRC[i]
                call    sg_move_one         ; move its body up to DEST, fix its ptr
                ; P -= 2 ; loop while P >= BASE
                pop     hl
                dec     hl
                dec     hl                  ; P -= 2
                ld      e,(ix+6)
                ld      d,(ix+7)            ; DE = BASE
                push    hl
                or      a
                sbc     hl,de               ; P - BASE
                pop     hl
                jr      nc,sg_sweep         ; P >= BASE -> more elements
                ; --- Phase G: publish new FRETOP, free the frame ---
                ld      l,(ix+8)
                ld      h,(ix+9)
                ld      (FRETOP),hl
                jr      sg_freeframe
sg_finish:
                ld      l,(ix+2)
                ld      h,(ix+3)            ; C
                ld      (FRETOP),hl         ; empty heap -> FRETOP = C
sg_freeframe:
                ld      hl,22
                add     hl,sp
                ld      sp,hl               ; free the 22-byte frame
                ret
; --- gc_slow: O(n^2) selection compaction, no buffer ---
; Fallback when the variable free area cannot hold the 2N-byte sort array under
; the live SP. Repeatedly walks all roots (MODE=2) to find the highest-ptr body
; not yet compacted, moves it up to DEST, until none remain. Correct for any n;
; slower. Moves with sg_move_one. BEST_PTR is frame +6 (the BASE slot) and
; BEST_DESC +16 (the GAP slot); both are unused in this path and clear of
; sg_walk_arrays' +12/+14 scratch. Frees only the 22-byte frame.
gc_nobuf:
                pop     hl                  ; drop [base]; no room -> in place
gc_slow:
                ; DEST (ix+8/9) is already CEIL on entry.
gcs_outer:
                xor     a
                ld      (ix+6),a
                ld      (ix+7),a            ; BEST_PTR = 0
                ld      a,2
                ld      (ix+20),a           ; MODE = 2 (selection)
                call    sg_walk
                ld      a,(ix+6)
                or      (ix+7)
                jr      z,gcs_done          ; no unprocessed root -> done
                ld      c,(ix+16)
                ld      b,(ix+17)           ; BC = BEST_DESC
                call    sg_move_one         ; move its body to DEST, fix ptr, DEST-=n
                jr      gcs_outer
gcs_done:
                ld      l,(ix+8)
                ld      h,(ix+9)
                ld      (FRETOP),hl         ; publish new FRETOP
                jr      sg_freeframe        ; no buffer reserved -> free frame only

; --- sg_move_one: BC = descriptor address -> move its heap body up to DEST ---
; (frame +8), set the descriptor's ptr to the new location, and DEST -= n.
; Overlap-safe (new_dest >= body, so LDDR). Used by the shell-sort sweep and by
; gc_slow. Clobbers A,B,C,D,E,H,L.
sg_move_one:
                ld      a,(bc)              ; A = n (body length)
                ld      e,a
                ld      d,0                 ; DE = n
                ld      l,(ix+8)
                ld      h,(ix+9)            ; HL = DEST
                or      a
                sbc     hl,de               ; HL = new_dest = DEST - n
                ld      (ix+8),l
                ld      (ix+9),h            ; DEST := new_dest
                push    bc                  ; guard descaddr
                ld      l,c
                ld      h,b
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = body (source)
                ld      l,(ix+8)
                ld      h,(ix+9)            ; HL = new_dest
                push    hl
                or      a
                sbc     hl,de               ; new_dest - body
                pop     hl                  ; HL = new_dest
                jr      z,smo_fixup         ; already in place -> skip the move
                ; HL = new_dest, DE = body, BC = descaddr
                ld      a,(bc)              ; A = n
                ld      c,a
                ld      b,0                 ; BC = n
                push    bc                  ; guard n         stack: [descaddr][n]
                add     hl,bc               ; new_dest + n
                dec     hl                  ; dstlast
                ex      de,hl               ; DE = dstlast ; HL = body (source base)
                add     hl,bc               ; body + n
                dec     hl                  ; srclast
                pop     bc                  ; BC = n          stack: [descaddr]
                lddr                        ; (HL)->(DE) downward, BC bytes
smo_fixup:
                pop     bc                  ; BC = descaddr
                ld      l,c
                ld      h,b
                inc     hl                  ; -> ptr field
                ld      a,(ix+8)
                ld      (hl),a
                inc     hl
                ld      a,(ix+9)
                ld      (hl),a              ; descaddr.ptr := new_dest (fixed up)
                ret

; --- sg_walk: visit every live root descriptor, calling sg_visit (HL = descaddr) ---
; (root set: docs/spec-basic-arrays-slice4c-string-scalar-unification.md §5.2)
; Roots: the scalar chain, string-array elements, DEF FN slots and the temp
; descriptor stack. Preserves IX (the strheap_gc frame). Clobbers A,B,C,D,E,H,L
; (+ sg_visit's).
sg_walk:
                call    sg_walk_scalars
                call    sg_walk_arrays
                call    sg_walk_fnframe
                ; fall through to sg_walk_temps
; temp-stack entries [TEMPPOOL, TEMPPT), stride 3.
sg_walk_temps:
                ld      hl,TEMPPOOL
sgw_tm_lp:
                ld      de,(TEMPPT)
                push    hl
                or      a
                sbc     hl,de               ; cursor - TEMPPT
                pop     hl
                ret     nc                  ; cursor >= TEMPPT -> done
                call    sg_visit            ; HL preserved by sg_visit
                ld      de,3
                add     hl,de
                jr      sgw_tm_lp
; --- sg_walk_fnframe: the DEF FN shadow slots [FN_PAREA, FN_FEND) --------
; A string formal's body is otherwise reachable from nothing the GC walks:
; str_set_key stores a temp copy's descriptor into the destination and then
; releases the temp, and while an FN call is live the destination is a shadow
; slot (scv_find consults fn_shadow_find first). Evidence: docs/spec-deffn-gcroot.md.
;
; Same shape as sg_walk_scalars: [name0][name1][type][value:8], a type==1
; entry's [len][ptr] descriptor at entry+3. Stride is the fixed FN_SLOTSZ. The
; end test is byte-wise against FN_FEND, as fn_shadow_find does: the area never
; crosses a page, and FN_FEND == low FN_PAREA means no FN call is in progress,
; so the first compare returns. The saved outer frames are walked afterward.
sg_walk_fnframe:
                ld      hl,FN_PAREA
sgw_fn_lp:
                ld      a,(FN_FEND)
                cp      l
                jr      z,sgw_fn_live_done  ; live frame done -> the saved frames
                push    hl                  ; [ENTRY]
                inc     hl
                inc     hl                  ; -> type field (entry+2)
                ld      a,(hl)
                cp      1
                jr      nz,sgw_fn_skip
                inc     hl                  ; -> descriptor (entry+3, NOT +2)
                call    sg_visit            ; visits [len][ptr]; preserves HL
sgw_fn_skip:
                pop     hl                  ; HL = entry base
                ld      a,FN_SLOTSZ
                add     a,l
                ld      l,a
                jr      sgw_fn_lp
sgw_fn_live_done:
                ; Saved outer frames: each is [prevFNSP:2][size:1][prefix], the prefix
                ; a copy of FN_BASE, so its parameter area runs from prefix+FN_CELLS to
                ; prefix+size. Same slot loop, different base and end.
                ld      hl,(FNSP)
sgw_fnf_lp:
                ld      a,h
                or      l
                ret     z                   ; the chain is walked
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = prevFNSP
                inc     hl
                ld      c,(hl)              ; C = size
                inc     hl                  ; HL -> the saved prefix
                push    de                  ; [prev]
                ld      a,c
                sub     FN_CELLS            ; A = the parameter area's length
                jr      z,sgw_fnf_next
                jr      c,sgw_fnf_next
                ld      b,a                 ; B = bytes of slots to walk
                ld      de,FN_CELLS
                add     hl,de               ; HL -> the frame's first slot
sgw_fnf_slot:
                push    bc
                push    hl                  ; [ENTRY]
                inc     hl
                inc     hl                  ; -> type field
                ld      a,(hl)
                cp      1
                jr      nz,sgw_fnf_skip
                inc     hl                  ; -> descriptor
                call    sg_visit            ; visits [len][ptr]; preserves HL
sgw_fnf_skip:
                pop     hl
                ld      de,FN_SLOTSZ
                add     hl,de
                pop     bc
                ld      a,b
                sub     FN_SLOTSZ
                jr      c,sgw_fnf_next
                jr      z,sgw_fnf_next
                ld      b,a
                jr      sgw_fnf_slot
sgw_fnf_next:
                pop     hl                  ; HL = prevFNSP
                jr      sgw_fnf_lp
; --- sg_walk_scalars: the scalar chain [PRGEND+2, ARYTAB) --------
; Every entry is [name0][name1][type][value...]; a type==1 (string) entry's
; value is the [len:1][ptr:2] descriptor at entry+3 -- visit it. Numeric
; entries (2/4/8) are never roots. Stride is elsize_from_type(type)+3. The end
; test is byte-wise against (ARYTAB), as scv_find does, so no register beyond
; A is disturbed by the test.
;
; The descriptor offset is entry+3 (past name, name, type); +2 would visit the
; type byte as a length (docs/spec-basic-arrays-slice4c-string-scalar-unification.md §9).
sg_walk_scalars:
                ld      hl,(PRGEND)
                inc     hl
                inc     hl                  ; HL = scalar-region base
sgw_sc_lp:
                ld      a,(ARYTAB+1)        ; end-of-region test, byte-wise
                cp      h
                jr      nz,sgw_sc_go
                ld      a,(ARYTAB)
                cp      l
                ret     z                   ; HL == ARYTAB -> every scalar scanned
sgw_sc_go:
                push    hl                  ; [ENTRY]
                inc     hl
                inc     hl                  ; -> type field (entry+2)
                ld      a,(hl)              ; A = type, kept on the stack across the visit
                push    af                  ; [ENTRY][TYPE]
                cp      1
                jr      nz,sgw_sc_skip
                inc     hl                  ; -> descriptor (entry+3, NOT +2)
                call    sg_visit            ; visits [len][ptr] at entry+3
sgw_sc_skip:
                pop     af                  ; A = type restored
                call    elsize_from_type    ; A = elsize (3 for strings); keeps BC,DE,HL
                pop     hl                  ; HL = entry base
                add     a,3                 ; A = total entry width
                add     a,l
                ld      l,a
                jr      nc,sgw_sc_lp
                inc     h
                jr      sgw_sc_lp
; string-array elements: every element (stride 3) of every type==1 array, from
; data_start (desc+6+2*ndim) to data_end (desc+stride). The element cursor and
; end live in frame +12/+14 (free during the walk; they are the sort's P/Q
; afterward).
sg_walk_arrays:
                ld      hl,(ARYTAB)         ; HL = first array descriptor
sgw_ar_lp:
                ld      a,(hl)
                or      a
                ret     z                   ; terminator -> every array scanned
                push    hl                  ; [DESC]
                inc     hl
                inc     hl                  ; -> type (+2)
                ld      a,(hl)
                cp      1
                jr      nz,sgw_ar_next      ; not a string array -> next desc
                inc     hl                  ; -> ndim (+3)
                ld      a,(hl)
                add     a,a
                add     a,6                 ; header size (6+2*ndim)
                pop     hl                  ; HL = desc
                push    hl
                ld      e,a
                ld      d,0
                add     hl,de               ; HL = data_start
                call    she_sthl_ix12
                pop     hl                  ; HL = desc
                push    hl
                call    ary_stride          ; DE = stride; HL(desc) preserved
                add     hl,de               ; HL = data_end
                ld      (ix+14),l
                ld      (ix+15),h           ; ARR_END = data_end
                call    she_ldhl_ix12       ; HL = CUR, kept in HL across the element loop
sgw_ar_elem:
                ld      e,(ix+14)
                ld      d,(ix+15)           ; DE = ARR_END
                or      a
                sbc     hl,de               ; CUR - END
                jr      nc,sgw_ar_next      ; CUR >= END -> done elements ([DESC] still on stack)
                add     hl,de               ; HL = CUR again
                push    hl
                call    sg_visit
                pop     hl
                inc     hl
                inc     hl
                inc     hl                  ; CUR += 3
                jr      sgw_ar_elem
sgw_ar_next:
                pop     hl                  ; HL = desc
                call    ary_stride          ; DE = stride; HL(desc) preserved
                add     hl,de               ; HL = next descriptor
                jr      sgw_ar_lp

; --- sg_visit: HL=descaddr -> if the descriptor names an in-range heap body,
; either count it (MODE=0: N++) or append its address to the fill buffer
; (MODE=1: store at CURSOR, CURSOR+=2). Preserves HL. Uses the enclosing
; frame (IX). Clobbers A,B,C,D,E.
sg_visit:
                call    sg_inrange          ; CF set iff a live in-range heap root; HL kept
                ret     nc
                ld      a,(ix+20)           ; MODE
                or      a
                jr      z,sgv_count         ; 0 = count
                dec     a
                jr      z,sgv_fill          ; 1 = fill
                ; MODE 2 = O(n^2) selection: track the highest ptr that is still
                ; < DEST (not yet compacted). BEST_PTR +6, BEST_DESC +16.
                push    hl
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = ptr
                pop     hl                  ; HL = descaddr
                ld      a,e
                sub     (ix+8)
                ld      a,d
                sbc     a,(ix+9)            ; ptr - DEST ; CF set = ptr < DEST (accept)
                ret     nc                  ; ptr >= DEST -> already compacted, skip
                ld      a,e
                sub     (ix+6)
                ld      a,d
                sbc     a,(ix+7)            ; ptr - BEST_PTR ; CF set = ptr < BEST_PTR
                ret     c                   ; not a new max -> keep the current best
                ld      (ix+6),e
                ld      (ix+7),d            ; BEST_PTR := ptr
                ld      (ix+16),l
                ld      (ix+17),h           ; BEST_DESC := descaddr
                ret
sgv_count:
                inc     (ix+4)              ; count: N++ (16-bit)
                ret     nz
                inc     (ix+5)
                ret
sgv_fill:
                ld      e,(ix+10)
                ld      d,(ix+11)           ; DE = CURSOR
                ld      a,l
                ld      (de),a
                inc     de
                ld      a,h
                ld      (de),a
                inc     de
                ld      (ix+10),e
                ld      (ix+11),d           ; CURSOR += 2
                ret

; --- sg_inrange: HL = descaddr -> CF set iff len>0 AND OLD_FRETOP <= ptr < CEIL
; (the descriptor names a live heap body, not a literal/STR_EMPTY/FLD_DESC/
; empty). Preserves HL. Clobbers A,D,E. Uses IX frame (+0 OLD_FRETOP, +2 CEIL).
sg_inrange:
                ld      a,(hl)
                or      a
                jr      z,sgir_no           ; len 0 -> not a root
                push    hl
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = ptr
                ; ptr >= OLD_FRETOP ?  (CF set from the sub/sbc = ptr < OLD_FRETOP)
                ld      a,e
                sub     (ix+0)
                ld      a,d
                sbc     a,(ix+1)
                jr      c,sgir_no_pop       ; ptr < OLD_FRETOP -> reject
                ; ptr < CEIL ?  (CF set = ptr < CEIL = accept)
                ld      a,e
                sub     (ix+2)
                ld      a,d
                sbc     a,(ix+3)
                pop     hl                  ; restore descaddr (POP keeps CF)
                ret                         ; CF set iff ptr < CEIL -> in range
sgir_no_pop:
                pop     hl
sgir_no:
                or      a                   ; CF clear -> not in range
                ret

; --- sg_shellsort: in-place shell sort (Knuth 3k+1 gaps) ---
; Sorts the N-element descriptor-address array at BASE (frame +4 N, +6 BASE)
; ascending by each element's ptr (word at descaddr+1). O(n^1.5) worst case.
; Frame: GAP (elements) +16, GAP2 (bytes) +10, outer pointer P +12, inner
; pointer Q +14, element being inserted (TMP) +18. Clobbers A,B,C,D,E,H,L.
sg_shellsort:
                ld      l,(ix+4)
                ld      h,(ix+5)
                ld      de,2
                or      a
                sbc     hl,de
                ret     c                   ; N < 2 -> already sorted
                ; gap = 1; while (3*gap+1 < N) gap = 3*gap+1
                ld      hl,1
sgs_grow:
                ld      d,h
                ld      e,l                 ; DE = gap (last valid candidate)
                add     hl,hl
                add     hl,de
                inc     hl                  ; HL = 3*gap+1
                push    hl
                ld      c,(ix+4)
                ld      b,(ix+5)
                or      a
                sbc     hl,bc               ; (3gap+1) - N
                pop     hl
                jr      c,sgs_grow          ; < N -> keep growing (gap = HL)
                ex      de,hl               ; HL = gap (last value that stayed < N)
sgs_gaploop:
                ld      (ix+16),l
                ld      (ix+17),h           ; GAP (elem)
                add     hl,hl               ; gap*2 (byte stride)
                ld      (ix+10),l
                ld      (ix+11),h           ; GAP2
                ; --- one gapped insertion pass ---
                ; P = BASE + GAP2   (first i = gap element)
                ld      l,(ix+6)
                ld      h,(ix+7)            ; BASE
                ld      e,(ix+10)
                ld      d,(ix+11)           ; GAP2
                add     hl,de
                call    she_sthl_ix12
sgs_outer:
                ; P < BASE + 2N ?  (P_end exclusive)
                ld      l,(ix+4)
                ld      h,(ix+5)
                add     hl,hl               ; 2N
                ld      e,(ix+6)
                ld      d,(ix+7)
                add     hl,de               ; HL = BASE + 2N = P_end
                ex      de,hl               ; DE = P_end
                ld      l,(ix+12)
                ld      h,(ix+13)           ; P
                or      a
                sbc     hl,de               ; P - P_end
                jr      nc,sgs_shrink       ; P >= P_end -> this pass done
                ; TMP = word[P]
                add     hl,de               ; HL = P again
                ld      a,(hl)
                ld      (ix+18),a
                inc     hl
                ld      a,(hl)
                ld      (ix+19),a           ; TMP = descaddr at P
                ; Q = P
                dec     hl                  ; HL = P again (it was P+1)
                ld      (ix+14),l
                ld      (ix+15),h           ; Q = P
sgs_inner:
                ; Qprev = Q - GAP2 ; if Qprev < BASE -> stop
                ld      l,(ix+14)
                ld      h,(ix+15)           ; Q
                ld      e,(ix+10)
                ld      d,(ix+11)           ; GAP2
                or      a
                sbc     hl,de               ; HL = Qprev
                ld      e,(ix+6)
                ld      d,(ix+7)            ; BASE
                push    hl                  ; guard Qprev
                or      a                   ; CF = 0 for the compare
                sbc     hl,de               ; Qprev - BASE
                pop     hl                  ; HL = Qprev
                jr      c,sgs_place         ; Qprev < BASE -> insertion point reached
                ; key(word[Qprev]) > key(TMP) ?  -> shift and continue
                ; keyprev = ptr(word[Qprev])
                push    hl                  ; guard Qprev
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = descaddr at Qprev
                call    sg_keyof            ; BC=descaddr -> DE = its ptr key
                ; keytmp = ptr(TMP)
                ld      c,(ix+18)
                ld      b,(ix+19)           ; BC = TMP descaddr
                push    de                  ; guard keyprev
                call    sg_keyof            ; -> DE = keytmp
                pop     bc                  ; BC = keyprev
                ; compare keyprev(BC) > keytmp(DE) ?  keytmp - keyprev < 0 (borrow)
                ld      a,e
                sub     c
                ld      a,d
                sbc     a,b                 ; CF set <=> keytmp < keyprev <=> keyprev > keytmp
                pop     hl                  ; HL = Qprev (POP keeps CF)
                jr      nc,sgs_place        ; keyprev <= keytmp -> insertion point
                ; shift: word[Q] = word[Qprev]; Q = Qprev (HL is already Qprev)
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = word[Qprev]
                dec     hl                  ; HL = Qprev
                ld      e,(ix+14)
                ld      d,(ix+15)           ; DE = Q
                ld      (ix+14),l
                ld      (ix+15),h           ; Q = Qprev
                ex      de,hl               ; HL = the old Q
                ld      (hl),c
                inc     hl
                ld      (hl),b              ; word[Q] = word[Qprev]
                jr      sgs_inner
sgs_place:
                ; word[Q] = TMP
                ld      l,(ix+14)
                ld      h,(ix+15)           ; Q
                ld      a,(ix+18)
                ld      (hl),a
                inc     hl
                ld      a,(ix+19)
                ld      (hl),a
                ; P += 2 ; next outer (inline: once per element per pass)
                ld      l,(ix+12)
                ld      h,(ix+13)
                inc     hl
                inc     hl
                ld      (ix+12),l
                ld      (ix+13),h
                jp      sgs_outer
sgs_shrink:
                ; gap = (gap-1)/3 ; if gap==0 done
                ld      l,(ix+16)
                ld      h,(ix+17)           ; GAP
                dec     hl                  ; gap-1
                call    sg_divby3           ; HL = (gap-1)/3
                ld      a,h
                or      l
                ret     z                   ; gap 0 -> fully sorted
                jp      sgs_gaploop

; --- sg_keyof: BC = descriptor address -> DE = its ptr key (word at desc+1). ---
; Preserves BC,HL. Clobbers DE only.
sg_keyof:
                push    hl
                ld      h,b
                ld      l,c
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = ptr
                pop     hl
                ret

; --- sg_divby3: HL = HL / 3 (unsigned, remainder discarded) ---------------
; Restoring shift-and-subtract. Clobbers A,B.
sg_divby3:
                xor     a                   ; A = running remainder
                ld      b,16                ; 16 quotient bits
sgd3_lp:
                add     hl,hl               ; dividend/quotient <<= 1, MSB -> CF
                rla                         ; rem = (rem<<1) | CF
                cp      3
                jr      c,sgd3_no
                sub     3
                inc     l                   ; quotient bit0 := 1 (bit0 just vacated)
sgd3_no:
                djnz    sgd3_lp
                ret

; --- str_body_copy: copy a string body given its descriptor ---------------
; in: HL = source descriptor address (stable: a scalar slot, array element or
; temp-stack entry; never a bare body address), DE = destination body (already
; allocated, big enough for the source's current length). Re-reads the source
; len and ptr from (HL) at call time, so a caller that allocated first (which
; may have moved bodies by GC) copies the right bytes; never cache a body
; pointer across heap_alloc. Used by aeng_copy_str in sub/arrays.asm.
; Clobbers A,B,C,D,E,H,L.
str_body_copy:
                ld      a,(hl)
                or      a
                ret     z                   ; empty: nothing to copy (DE untouched)
                push    de
                ld      c,a
                ld      b,0
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = source body (fresh)
                ex      de,hl               ; HL = source body
                pop     de                  ; DE = dest body (restored)
                ldir
                ret

; --- sh_temp_push_alloc: A=length -> push a temp-descriptor-stack entry ----
; owning a fresh heap body of that length. out:
;   CF clear = temp-descriptor stack overflow (no slot pushed; A=2).
;   CF set   = a slot was pushed (TEMPPT advanced). B = error code
;              (0 ok / 1 heap OOM). HL = slot addr, DE = body-to-fill (0 iff
;              length 0 or heap OOM). On success the slot is [len][body]; on
;              heap OOM it is left neutralised [0][0].
; The slot is zeroed before heap_alloc runs, so a GC triggered by the alloc sees
; len=0 and skips it (a stale in-range ptr would be a phantom root). The real
; [len][body] is written after the alloc returns. Callers read B, not the slot
; length, to detect OOM. Clobbers A,B,C,D,E,H,L.
sh_temp_push_alloc:
                push    af                  ; [len] guard the requested length
                ld      hl,(TEMPPT)         ; HL = the slot: the next free one
                push    hl                  ; [len][slot]
                ld      de,3
                add     hl,de               ; HL = the new TEMPPT
                push    hl                  ; [len][slot][new]
                ld      de,TEMPBASE+1
                or      a
                sbc     hl,de               ; new TEMPPT - (TEMPBASE+1)
                pop     de                  ; DE = new TEMPPT   [len][slot]
                pop     hl                  ; HL = slot         [len]
                jr      nc,stpa_overflow    ; new TEMPPT > TEMPBASE -> overflow
                ld      (TEMPPT),de         ; slot visible; HL = slot addr
                ; zero the slot so it is not a GC root during the alloc
                xor     a
                ld      (hl),a
                inc     hl
                ld      (hl),a
                inc     hl
                ld      (hl),a
                dec     hl
                dec     hl                  ; HL = slot addr
                pop     af                  ; A = length     [ ]
                or      a
                jr      z,stpa_len0         ; length 0 -> slot [0][0], DE=0, ok
                push    hl                  ; [slot] guard slot addr
                push    af                  ; [slot][len] guard length across heap_alloc
                call    heap_alloc          ; A=len -> CF+HL=body / CF clear=OOM
                jr      nc,stpa_oom
                ex      de,hl               ; DE = body
                pop     af                  ; A = length   [slot]
                pop     hl                  ; HL = slot     [ ]
                ld      (hl),a              ; slot.len = length
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; slot.ptr = body
                dec     hl
                dec     hl                  ; HL = slot addr
                ld      b,0                 ; err = 0 (ok)
                scf
                ret
stpa_oom:
                pop     af                  ; discard [len]   [slot]
                pop     hl                  ; HL = slot addr  [ ]
                ld      b,1                 ; err = 1 (heap OOM)
                jr      stpa_de0            ; no body (slot already neutralised [0][0])
stpa_len0:
                ld      b,0                 ; err = 0 (an empty string is not an error)
stpa_de0:
                ld      de,0                ; body = 0
                scf                         ; a slot WAS obtained (empty)
                ret
stpa_overflow:
                pop     af                  ; discard [len]
                ld      a,2
                or      a                   ; CF clear -> no slot at all (A=2)
                ret

; --- sh_append: op=2 (APPEND), the concat accumulator step -----------------
; Append the string at SH_SRC (any stable descriptor: temp / var slot / RVDESC)
; onto the accumulator temp at SH_DEST, in place: the slot stays put, only its
; len/ptr change (the old body becomes garbage). Each operand is fully
; evaluated and appended before the next, so operands whose own evaluation
; pushes temps (`"A"+MID$("XY"+"Z",1,2)+"B"`) need no contiguity assumption.
; SH_ERR: 0 ok / 1 heap OOM (SH_DEST unchanged, still valid) / 3 combined
; length > STRMAX. (2, temp overflow, cannot occur: no slot is allocated.)
; Clobbers A,B,C,D,E,H,L.
;
; The length test comes before any allocation on purpose: the error costs no
; pool and leaves R valid, so a small pool reports the length error rather than
; out-of-space.
sh_append:
                call    she_dest
                ld      a,(hl)              ; lenR
                ld      c,a                 ; C = lenR
                call    she_src
                ld      a,(hl)              ; lenTk
                add     a,c                 ; total = lenR + lenTk
                jr      c,sap_toolong       ; over STRMAX -> error 3; nothing touched yet
sap_ok:
                or      a
                jr      z,sap_empty         ; total 0 -> R becomes empty
                ld      b,a
                ld      a,(iy+SHB_OP)
                cp      2
                ld      a,b                 ; A = total again (`ld` keeps the flags)
                jr      nz,sap_realloc      ; op 22 (a later `+` of a chain): full realloc
                                            ; as the reference allocates the whole new
                                            ; body while the old one is live; only the
                                            ; first `+` (op 2) grows its snapshot in place
                                            ; Evidence: scratchpad/concat3_measure.out.
                call    sap_try_extend      ; grow R in place if it is the top body;
                jr      c,sap_release       ; A/C restored if not
sap_realloc:
                push    af                  ; [total] guard
                call    heap_alloc          ; A=total -> CF+HL=newbody / CF clear=OOM.
                                            ; May GC; R and Tk are re-read below
                jr      nc,sap_oom
                pop     af                  ; A = total (= ROOM)
                push    hl                  ; [newbody] guard
                push    af                  ; [newbody][total]
                ld      c,a                 ; C = ROOM remaining
                ex      de,hl               ; DE = newbody (dest cursor)
                call    she_dest        ; R descriptor
                call    sap_copy_clamped    ; copy min(lenR,ROOM) of R's body; DE+=, C-=
                call    she_src         ; Tk descriptor
                call    sap_copy_clamped    ; copy min(lenTk,remaining) of Tk's body
                pop     af                  ; A = total     [newbody]
                pop     de                  ; DE = newbody  [ ]
                call    she_out             ; the result's slot
                ld      (hl),a              ; R.len = total
                inc     hl
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; R.ptr = newbody (old R body -> garbage)
                xor     a
                jr      sap_err0            ; SH_ERR = 0, then release
sap_empty:
                call    she_out
                xor     a
                ld      (hl),a              ; R.len = 0
                inc     hl
                ld      (hl),a
                inc     hl
                ld      (hl),a              ; R.ptr = 0
sap_err0:
                ld      (iy+SHB_ERR),a
                ; fall through
; --- sap_release: the operand is consumed -----------------------------------
; Once Tk's bytes are in R, a Tk that is the newest temp-stack entry is popped,
; so function operands of a flat chain do not hold their descriptors to the end
; of the statement. A variable, literal or older temp is left alone. SH_ERR is
; already 0 on every path here.
; Evidence: scratchpad/tempst_probe.py.
sap_release:
                call    she_src
                ; fall through
; --- sh_pop_top: HL = a descriptor; pop it iff it is the newest temp-stack ---
; entry (a variable, literal or older temp is left alone). Clobbers A,D,E,H,L.
sh_pop_top:
                ld      de,(TEMPPT)
                dec     de
                dec     de
                dec     de                  ; DE = the newest entry (TEMPPT-3)
                or      a
                sbc     hl,de
                ret     nz                  ; not the newest entry -> keep it
                ld      (TEMPPT),de         ; pop: its body is garbage now
                ret
sap_oom:
                pop     af                  ; discard [total]
                ld      a,1
sap_ser:
                jp      she_seterr_ret      ; heap OOM -- R left unchanged (valid)
sap_toolong:
                ld      a,3                 ; combined length > STRMAX
                jr      sap_ser             ; R unchanged; main maps 3 to FPERR_STRLONG
                                            ; (docs/spec-basic-strlong.md: String too long on VG-8020, CF-3300)
; --- sap_try_extend: grow R's body in place when R is the top heap allocation ---
; (docs/spec-concatpeak.md; both references cope at 3L+4)
;
; The heap grows downward from FRETOP, so the newest body sits exactly at
; FRETOP; in `A$ + B$` that is the operand-1 snapshot. Extending it costs only
; the ext new bytes instead of a fresh lenR+lenTk body allocated while the old
; one is live (peak 3L instead of 4L), and leaves no garbage: the new body
; [F-ext, F+lenR) covers the old one exactly.
;
; The downward move is safe: R's bytes go from [F, F+lenR) to
; [F-ext, F-ext+lenR), dest < src, so a forward `ldir` is correct despite the
; overlap. Tk is then written to [F-ext+lenR, F+lenR). Every heap body lies at
; >= FRETOP = F and Tk cannot lie inside R's old range, so Tk is at >= F+lenR,
; never inside the write range. A literal or STRSCR source is not in the heap
; and sits below the pool floor.
;
;   in:  A = total (already clamped to STRMAX), C = lenR,
;        SH_DEST = R's descriptor, SH_SRC = Tk's descriptor
;   out: CF set   = done. R.len/R.ptr updated, FRETOP lowered, SH_ERR = 0.
;        CF clear = not applicable (R has no body, or is not the top allocation,
;                   or the extension would cross the pool floor). A and C are
;                   restored so the caller's realloc path runs unchanged.
; Clobbers B,D,E,H,L (and A/C only on the CF-set path).
sap_try_extend:
                ld      b,a                 ; B = total (A restored at every no-exit)
                ld      a,c
                or      a
                jr      z,sate_no           ; R has no body to extend
                call    she_dest
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = R.ptr
                ld      hl,(FRETOP)
                or      a
                sbc     hl,de
                jr      nz,sate_no          ; R is not the top allocation
                ld      a,b
                sub     c                   ; A = ext = total - lenR
                jr      z,sate_len_only     ; the clamp swallowed all of Tk
                ld      e,a
                ld      d,0                 ; DE = ext
                ld      hl,(FRETOP)
                or      a
                sbc     hl,de               ; HL = newstart
                ; strheap_floor clobbers A,B,C,D,E,H,L (strheap_ceiling inside it loads
                ; bc), so total and lenR are saved across the call.
                push    bc                  ; [total|lenR]
                push    hl                  ; [total|lenR][newstart]
    IF CLEARPOOL
                call    strheap_floor       ; the same floor heap_alloc honours
    ELSE
                call    strheap_aryend
                inc     hl
                inc     hl                  ; body must start above the sentinel
    ENDIF
                ex      de,hl               ; DE = floor
                pop     hl                  ; HL = newstart          [total|lenR]
                push    hl
                or      a
                sbc     hl,de
                pop     hl                  ; HL = newstart (flags kept)
                pop     bc                  ; B = total, C = lenR (pop keeps CF)
                jr      nc,sate_fits
sate_no:
                ld      a,b                 ; restore total for the realloc path
                or      a                   ; CF clear
                ret
sate_fits:
                ld      (FRETOP),hl         ; the body starts here now
                ld      d,h
                ld      e,l                 ; DE = dest cursor
                push    bc                  ; [total|lenR]
                call    she_dest
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; HL = R's OLD body (the old FRETOP)
                ld      b,0                 ; BC = lenR
                ldir                        ; move R down; DE = newstart + lenR
                pop     bc                  ; B = total, C = lenR
                push    bc                  ; [total|lenR]
                ld      a,b
                sub     c
                ld      c,a
                ld      b,0                 ; BC = ext (what is left for Tk)
                call    she_src
                inc     hl
                ld      a,(hl)
                inc     hl
                ld      h,(hl)
                ld      l,a                 ; HL = Tk's body
                ldir                        ; append Tk's first `ext` bytes
                pop     bc                  ; B = total
sate_write:
                call    she_dest
                ld      (hl),b              ; R.len = total
                inc     hl
                ld      de,(FRETOP)
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; R.ptr = FRETOP
                xor     a
                ld      (iy+SHB_ERR),a
                scf                         ; handled
                ret
sate_len_only:
                ; total == lenR: R keeps its body, only the length changes.
                jr      sate_write

; sap_copy_clamped: HL=source descriptor, DE=dest body cursor, C=room remaining.
; Copies min(source_len, C) bytes of the source's current body to (DE); advances
; DE past them and reduces C by the count. Source len+ptr are re-read fresh
; (safe after a GC). Clobbers A,B,HL.
sap_copy_clamped:
                ld      a,(hl)              ; source len
                cp      c
                jr      c,sacc_have         ; len < room -> copy len
                ld      a,c                 ; else copy room
sacc_have:
                or      a
                ret     z                   ; nothing to copy
                ld      b,a                 ; B = count
                ld      a,c
                sub     b
                ld      c,a                 ; ROOM -= count
                inc     hl
                ld      a,(hl)              ; ptr-lo
                inc     hl
                ld      h,(hl)              ; ptr-hi
                ld      l,a                 ; HL = source body
sacc_lp:
                ld      a,(hl)
                ld      (de),a
                inc     hl
                inc     de
                djnz    sacc_lp
                ret

; --- sh_hex_build / sh_oct_build: op=6/7 handlers ---------------------------
; SH_NUM = n (unsigned 16-bit) -> push a temp-descriptor-stack entry holding n's
; hex/octal text (uppercase, no leading zeros, at least one digit: HEX$(0) =
; "0"). Digits are built in NUMBUF (shared with the main ROM; free here because
; this runs mid string-expression evaluation, before any PRINT item formatting
; could use it) and committed via sh_temp_push_alloc. sh_hex_digit/sh_oct_digit
; are local copies of the resident leaves in basic/list.asm, which a page-0
; tenant cannot call. SH_ERR: 0 ok / 1 heap OOM / 2 temp stack full.
sh_hex_build:
                ld      e,(iy+SHB_NUM)
                ld      d,(iy+SHB_NUM+1)
                ld      hl,NUMBUF
                ld      c,0                 ; C = digit count so far
                ld      b,0                 ; B = "a non-zero nibble seen" flag
                ld      a,d
                call    shx_nib_hi
                ld      a,d
                call    shx_nib_lo
                ld      a,e
                call    shx_nib_hi
                ld      a,e
                and     $0F                 ; the last nibble is always emitted
                call    sh_hex_digit
                ld      (hl),a
                inc     hl
                inc     c
                ld      a,c                 ; A = total digit count (1..4)
shb_hex_tail:                               ; shared with sh_oct_build: A = count, digits in NUMBUF
                push    af                  ; guard the count             [CNT]
                call    sh_temp_push_alloc  ; CF clear=overflow / CF set:B=err,DE=body
                jr      nc,shb_hex_full
                call    she_putp
                ld      a,b
                ld      (iy+SHB_ERR),a          ; err (0 ok / 1 heap OOM)
                or      a
                jr      z,shb_hex_fill      ; ok -> fill (DE=body, count>=1)
                pop     af                  ; heap OOM -> discard [CNT], leave SH_ERR=1
                ret
shb_hex_fill:
                pop     af                  ; A = count                    [ ]
                ld      c,a
                ld      hl,NUMBUF
shb_hex_cp:
                ld      a,(hl)
                ld      (de),a
                inc     hl
                inc     de
                dec     c
                jr      nz,shb_hex_cp
                ret
shb_hex_full:
                pop     af                  ; discard [CNT]
                ld      a,2
                jp      she_seterr_ret
shx_nib_hi:
                rrca
                rrca
                rrca
                rrca
shx_nib_lo:
                and     $0F
                jr      nz,shx_emit         ; non-zero nibble -> always emit
                ld      a,b
                or      a
                ret     z                   ; still in leading zeros -> skip
                xor     a                   ; a zero after a non-zero -> emit 0
shx_emit:
                ld      b,1                 ; mark: emit everything from now on
                call    sh_hex_digit
                ld      (hl),a
                inc     hl
                inc     c
                ret
sh_hex_digit:
                cp      10
                jr      c,shx_dec
                add     a,'A'-10
                ret
shx_dec:
                add     a,'0'
                ret
; --- sh_free_gap: op=15 handler, the FRE("") value (docs/spec-basic-binfre.md §4) -
; -> SH_PTR = the number of bytes still allocatable; SH_ERR = 0 always.
;
; With CLEARPOOL this is `FRETOP - strheap_floor()`: what is left of the pool
; `CLEAR n` sized. The floor comes from the same call heap_alloc makes, so FRE
; cannot drift from what an allocation will accept. The pool owns its floor
; address, so there is no +2 (`CLEAR 100` then a 100-byte string reads 0).
sh_free_gap:
                ; Compact first: the heap is a bump allocator that only collects on a
                ; collision, so FRETOP still counts every dead temp (`A$=STRING$(100,"A")`
                ; leaves 200 bytes of garbage). The reference recovers a dropped string
                ; at the next FRE(s$).
                call    strheap_gc
    IF CLEARPOOL
                call    strheap_floor       ; HL = the pool floor
    ELSE
                call    strheap_aryend      ; HL = ARYEND (the $0000 terminator)
                inc     hl
                inc     hl                  ; +2: heap_alloc's own floor
    ENDIF
                ex      de,hl
                ld      hl,(FRETOP)
                or      a
                sbc     hl,de               ; HL = FRETOP - floor
                jr      nc,sfg_have
sfg_zero:
                ld      hl,0                ; a full heap must read 0, never negative
sfg_have:                                   ; common tail: SH_PTR = HL, SH_ERR = 0
                call    she_putp
sfg_ok:
                xor     a
                jp      she_seterr_ret

    IF CLEARPOOL
; --- sh_free_vars: op=17 handler -- FRE(n), free VARIABLE space --------------
; -> SH_PTR = `varceil - ARYEND`, the room the variable/array region still has
; before it reaches the string pool; SH_ERR = 0 always.
;
; sh_free_gap answers the other pool. No GC here, on purpose: GC compacts string
; bodies, and moves neither ARYEND nor the ceiling, so it could not change this
; answer.
;
; The ceiling is strheap_varceil, not strheap_floor: the file-channel table sits
; between them, so `MAXFILES=n` shows in FRE(0) and not in FRE(""), as on the
; reference. No +2 on ARYEND: FRE(0) is calibrated to the VG-8020's readings
; (28815 at boot), not to a byte count of this machine's own map.
sh_free_vars:
                call    strheap_aryend      ; HL = ARYEND (the $0000 terminator)
                push    hl
                call    strheap_varceil     ; HL = the variable ceiling (clobbers D,E)
                pop     de                  ; DE = ARYEND
                or      a
                sbc     hl,de               ; HL = varceil - ARYEND
                jr      nc,sfg_have         ; SH_PTR = the gap, SH_ERR = 0
                jr      sfg_zero            ; region already at/over the floor -> 0

; --- sh_ctl_reset: op=20 -- (re)derive the control pool's top and floor ------
; (docs/spec-basic-trapsvc.md §11-§16)
; CTLTOP := strheap_varceil(); CSP := GSP := FSP := TSP := CTLTOP;
; CTLLIM := ARYEND+2. SH_ERR always 0. Clobbers everything (tenant convention).
;
; CTLTOP is varceil because that is the reference's STKTOP:
; `(ceiling - files) - string space`, the expression already used for the
; channel table and the string pool.
;
; This is the only pool operation that crosses a slot, and it must be the only
; one: it needs strheap_varceil (POOLSIZE/HIMEM/MAXF) and strheap_aryend (an
; array-chain walk), both sub-ROM knowledge, and it runs from clear_vars (cold
; boot, RUN, NEW, CLEAR). The push and pop paths are main-ROM, touch only RAM,
; and sit on the GOSUB/FOR hot path, so they must not CALSLT (docs/spec-basic-interpspeed.md).
;
; Do not wrap this in `IF CLEARPOOL`: it is already inside the block opened for
; sh_free_vars/sh_chan_addr, and pasmo accepts the unbalanced pair silently.
sh_ctl_reset:
                ; FNSP is power-on garbage until written and `sg_walk_fnframe` walks
                ; that chain on the first GC, so zero it here (no FN call is live
                ; across NEW / RUN / CLEAR).
                ld      hl,0
                ld      (FNSP),hl
                call    strheap_varceil     ; HL = the pool top (= reference STKTOP)
                ld      (STKTOP),hl         ; published for heap_reset (main), which
                                            ; derives MEMSIZ etc. from it
                ld      (CTLTOP),hl
                ld      (CSP),hl
                ld      (GSP),hl
                ld      (FSP),hl
                ld      (TSP),hl
                call    she_putp
                call    strheap_ctllim      ; CTLLIM := ARYEND+2 (and STREND)
                jr      sfg_ok              ; SH_ERR = 0

; --- sh_chan_addr: op=18 handler -- the dynamic file-channel block address ---
; SH_LEN = channel 0..MAXF -> SH_PTR = FCB #ch = MEMSIZ + 2 + 2*(MAXF+1) + ch*FCH_BLKSZ
; SH_ERR = 0 always (the caller has range-checked the channel through
; fch_valid; an out-of-range one would address past the table).
;
; Layout, bottom up: MEMSIZ, 2 B gap, FILTAB's pointer table (2 B a channel,
; #0 included), then FCB #0, #1 .. #MAXFILES. The table's bytes stay reserved;
; nothing here writes FILTAB. Reached from basic/files.asm's fch_ctx_addr.
sh_chan_addr:
                call    strheap_memsiz      ; HL = MEMSIZ: the table base is MEMSIZ+2.
                                            ; Not varceil: its CSP clamp moves it onto
                                            ; the control frames
                ld      a,(MAXF)
                inc     a
                inc     a                   ; + 1: the 2 B from MEMSIZ to FILTAB
                add     a,a                 ; the pointer table's size (+ those 2)
                ld      e,a
                ld      d,0
                add     hl,de               ; HL = FCB #0
                ld      a,(iy+SHB_LEN)          ; A = channel number, 0..MAXFILES
                or      a
                jr      z,sca_have          ; channel 0 -> the first block
                ld      b,a
                ld      de,FCH_BLKSZ        ; the 265 B block stride
sca_lp:
                add     hl,de
                djnz    sca_lp
sca_have:
                jr      sfg_have            ; SH_PTR = HL, SH_ERR = 0
    ENDIF

; --- sh_bin_build: op=14 handler (docs/spec-basic-binfre.md §3.1) ------------
; SH_NUM = n (unsigned 16-bit) -> push a temp-descriptor-stack entry holding n's
; binary text: no leading zeros, always >=1 digit (BIN$(0)="0"), up to sixteen.
;
; No scratch buffer, unlike sh_hex_build/sh_oct_build: NUMBUF is 8 bytes and
; BIN$ needs sixteen (and the MID$ statement aliases NUMBUF). Instead count the
; significant bits first, allocate exactly that many (sh_temp_push_alloc takes
; the digit count in A), then emit straight into the body MSB-first. The count
; loop leaves HL pre-shifted so the most significant 1 is in bit 15, which is
; what the emit loop wants.
;
; n=0 takes the count-1 path with HL=0, so the emit loop writes a single '0'
; with no special case.
; SH_ERR: 0 ok / 1 = heap OOM / 2 = temp-descriptor stack full.
sh_bin_build:
                ld      l,(iy+SHB_NUM)
                ld      h,(iy+SHB_NUM+1)
                ld      c,1                 ; BIN$(0) is one digit
                ld      a,h
                or      l
                jr      z,sbb_have
                ld      c,16
sbb_lead:
                bit     7,h                 ; normalise: shift until the top bit is
                jr      nz,sbb_have         ; the most significant 1, counting down
                add     hl,hl
                dec     c
                jr      sbb_lead
sbb_have:
                ld      a,c                 ; A = ndigits (1..16)
                push    bc                  ; guard the count             [CNT]
                push    hl                  ; guard the normalised value  [CNT][VAL]
                call    sh_temp_push_alloc  ; CF clear=overflow / CF set:B=err,DE=body
                jr      nc,sbb_full
                call    she_putp
                ld      a,b
                ld      (iy+SHB_ERR),a          ; err (0 ok / 1 heap OOM)
                or      a
                pop     hl                  ; HL = normalised value       [CNT]
                pop     bc                  ; C  = ndigits                [ ]
                ret     nz                  ; heap OOM -> leave SH_ERR=1 (POP keeps
                                            ; the flags); ok -> fill (DE=body)
sbb_lp:
                ld      a,'0'
                bit     7,h
                jr      z,sbb_emit
                inc     a                   ; '1'
sbb_emit:
                ld      (de),a
                inc     de
                add     hl,hl
                dec     c
                jr      nz,sbb_lp
                ret
sbb_full:
                pop     hl                  ; discard [VAL]
                pop     bc                  ; discard [CNT]
                jr      shf_full            ; SH_ERR = 2

sh_oct_build:
                ld      e,(iy+SHB_NUM)
                ld      d,(iy+SHB_NUM+1)
                ld      hl,NUMBUF
                ld      b,0                 ; leading-zero suppression flag
                ld      a,d                 ; digit 0 = bit 15
                rlca
                ld      a,0
                rla
                call    sho_digit_susp
                sla     e
                rl      d
                ld      c,5                 ; five remaining 3-bit groups
sho_lp:
                call    sho_shift3
                dec     c
                jr      z,sho_last
                call    sho_digit_susp
                jr      sho_lp
sho_last:
                call    sh_oct_digit
                ld      (hl),a
                inc     hl                  ; HL = end (NUMBUF + ndigits)
                ld      de,NUMBUF
                or      a
                sbc     hl,de               ; HL = ndigits (1..6; H=0)
                ld      a,l                 ; A = ndigits
                jp      shb_hex_tail        ; push the temp, copy NUMBUF (the tail
                                            ; sh_hex_build shares)
; emit octal digit in A unless it is a leading zero (B tracks "seen non-zero").
sho_digit_susp:
                or      a
                jr      nz,sho_set
                ld      a,b
                or      a
                ret     z                   ; leading zero -> skip
                xor     a                   ; non-leading zero -> emit '0'
sho_set:
                ld      b,1
                call    sh_oct_digit
                ld      (hl),a
                inc     hl
                ret
; sho_shift3: shift DE left 3 bits, return the 3 bits that fell off the top in A.
sho_shift3:
                xor     a                   ; (flags dead: `sla e` sets CF for `rla`)
                sla     e
                rl      d
                rla
                sla     e
                rl      d
                rla
                sla     e
                rl      d
                rla
                and     7
                ret
sh_oct_digit:
                add     a,'0'
                ret

; --- sh_fill: op=8 handler -- push a temp of SH_LEN bytes, each = SH_FILLBYTE --
; (the shared tail of SPACE$/STRING$/CHR$, reached from basic/str-engine.asm).
; out: SH_PTR = the new temp descriptor. SH_ERR 0/1/2 as the other ops.
; Clobbers A, B, C, D, E, H, L.
sh_fill:
                ld      a,(iy+SHB_LEN)
                call    sh_temp_push_alloc  ; CF clear=overflow / CF set:B=err,DE=body
                jr      nc,shf_full
                call    she_putp
                ld      a,b
                ld      (iy+SHB_ERR),a          ; err (0 ok / 1 heap OOM)
                or      a
                ret     nz                  ; heap OOM -> no body to fill (DE=0)
                ld      a,d
                or      e
                ret     z                   ; length 0 -> nothing to fill
shf_fill:
                ld      b,(iy+SHB_LEN)      ; B = fill count
                ld      a,(iy+SHB_FILLBYTE)
shf_lp:
                ld      (de),a
                inc     de
                djnz    shf_lp
                ret
shf_full:
                ld      a,2
                jp      she_seterr_ret

; --- sh_mid_store: op=9 handler -- the MID$ statement's store ----------------
; (reached from basic/str-engine.asm ex_mid_stmt, after n/m are parsed).
; in: SH_SRC = B$ (RHS) descriptor address, SH_DEST = A$ (target) descriptor
; address, SH_START = n (1-based, full 16-bit; its high byte aliases SH_COUNT),
; SH_NUM = m (cap request, $00FF if omitted).
; Validates 1<=n<=La (La read from SH_DEST); SH_ERR=3 on failure (the caller
; maps it to "syntax error"). Otherwise avail=La-n+1, cap=min(avail,m),
; k=min(cap,Lb), and k bytes of B$'s current bytes overwrite A$'s body from
; body+(n-1). LEN(A$) never changes. Clobbers A, B, C, D, E, H, L.
sh_mid_store:
                ld      c,(iy+SHB_START)       ; BC = n (16-bit; C=lo,B=hi via
                ld      b,(iy+SHB_START+1)
                                            ; the SH_START/SH_COUNT alias)
                ld      a,b
                or      a
                jr      nz,smd_range        ; n > 255 -> error
                ld      a,c
                or      a
                jr      z,smd_range         ; n == 0 -> error
                call    she_dest        ; HL -> A$ descriptor
                ld      a,(hl)              ; A = La
                cp      c
                jr      c,smd_range         ; La < n -> error
                sub     c                   ; A = La - n
                inc     a                   ; A = avail = La-n+1 (1..La)
                ld      b,a                 ; B = avail
                ld      a,(iy+SHB_NUM+1)    ; m = SH_NUM (16-bit)
                or      a
                jr      nz,smd_have_cap     ; m >= 256 -> cap = avail (B)
                ld      a,(iy+SHB_NUM)
                cp      b
                jr      nc,smd_have_cap     ; m >= avail -> cap = avail (B)
                ld      b,a                 ; cap = m
smd_have_cap:
                ; k = min(cap, Lb). cap in B, Lb = (SH_SRC).
                call    she_src         ; HL -> B$ descriptor
                ld      a,(hl)              ; A = Lb
                cp      b
                jr      nc,smd_k            ; Lb >= cap -> k = cap (B unchanged)
                ld      b,a                 ; k = Lb
smd_k:
                ld      a,b
                or      a
                jr      z,smd_done          ; k == 0 -> nothing to copy
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = B$ body (source)
                push    de                  ; guard source                 [SRC]
                push    bc                  ; guard k (B)                  [SRC][K]
                call    she_dest        ; HL = A$ descriptor address
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = A$ body (dest base)
                pop     bc                  ; BC restored: B=k             [SRC]
                ld      a,c                 ; A = n (1-based; write_ptr = body+(n-1)):
                                            ; C still holds SH_START's low byte
                dec     a
                add     a,e
                ld      e,a
                jr      nc,smd_nocarry
                inc     d
smd_nocarry:
                pop     hl                  ; HL = B$ body (source)          [ ]
                ld      c,b
                ld      b,0                 ; BC = k
                ldir                        ; overwrite k bytes of A$ with
                                            ; B$'s bytes
smd_done:
                xor     a
                jr      smd_ser
smd_range:
                ld      a,3
smd_ser:
                jp      she_seterr_ret

; --- sh_cmp_bits: op=10 handler -- the unsigned string comparator ------------
; (reached from basic/str-engine.asm str_cmp_bits).
; in: HL = lhs descriptor, DE = rhs descriptor. out: A = 1 (lhs<rhs) / 2 (equal)
; / 4 (lhs>rhs), the encoding ev_rel_str intersects with its requested-bits mask.
; Compares bytes by raw unsigned value; at the first differing byte the smaller
; one's string is less; if all shared bytes match, the shorter string is less;
; same length and all bytes equal -> equal. Clobbers A, B, C, D, E, H, L.
sh_cmp_bits:
                ld      a,(hl)              ; A = lhslen
                ld      b,a                 ; B = lhslen (temp, for the tie-break)
                ld      a,(de)              ; A = rhslen
                cp      b
                jr      z,scmp_tb_eq
                jr      c,scmp_tb_gt        ; rhslen < lhslen -> lhs > rhs
                ld      a,1                 ; rhslen > lhslen -> lhs < rhs
                jr      scmp_tb_push
scmp_tb_eq:
                ld      a,2
                jr      scmp_tb_push
scmp_tb_gt:
                ld      a,4
scmp_tb_push:
                push    af                  ; stash the tie-break bit
                ld      a,(de)              ; A = rhslen
                ld      c,a
                ld      b,0                 ; BC = rhslen
                ld      a,(hl)              ; A = lhslen
                cp      c
                jr      nc,scmp_minlen_c    ; lhslen >= rhslen -> min = rhslen(C)
                ld      c,a                 ; else min = lhslen
scmp_minlen_c:
                ; C = minlen. Resolve both bodies (dereference [len][ptr]);
                ; BC = minlen survives below.
                inc     hl
                ld      a,(hl)              ; lhs ptr-lo
                inc     hl
                ld      h,(hl)              ; lhs ptr-hi
                ld      l,a                 ; HL = lhs body
                ex      de,hl               ; DE = lhs body, HL = rhs desc
                inc     hl
                ld      a,(hl)              ; rhs ptr-lo
                inc     hl
                ld      h,(hl)              ; rhs ptr-hi
                ld      l,a                 ; HL = rhs body
                ex      de,hl               ; HL = lhs body, DE = rhs body
                ld      a,c
                or      a
                jr      z,scmp_tie          ; minlen 0 -> nothing to compare
scmp_loop:
                ld      a,(de)              ; A = rhsbyte
                cp      (hl)                ; vs lhsbyte (raw unsigned compare)
                jr      z,scmp_eqbyte
                jr      c,scmp_gt           ; rhsbyte < lhsbyte -> lhs > rhs
                jr      scmp_lt             ; rhsbyte > lhsbyte -> lhs < rhs
scmp_eqbyte:
                inc     hl
                inc     de
                dec     bc
                ld      a,b
                or      c
                jr      nz,scmp_loop
scmp_tie:
                pop     af                  ; A = the stashed tie-break bit
                ret
scmp_gt:
                pop     af
                ld      a,4
                ret
scmp_lt:
                pop     af
                ld      a,1
                ret

; --- sh_instr_search: op=11 handler -- the INSTR search body ----------------
; (reached from basic/str-engine.asm instr_search, after a$/b$/p are parsed
; and snapshotted).
; in: SH_SRC = a$ temp descriptor address, SH_DEST = b$ temp descriptor
; address, SH_P = p (already validated >=1). out: SH_PTR = 1-based match
; position, or 0 if not found.
; Empty b$: result = p if p <= len_a, else 0. Otherwise max_start =
; len_a-len_b+1 (carry on the subtraction -> no room -> 0); if p > max_start,
; no match; else try start = p..max_start, comparing len_b bytes each time.
; Clobbers A, B, C, D, E, H, L, IX, IY.
sh_instr_search:                            ; IY = the block on entry
                call    she_src
                push    hl
                pop     ix                  ; IX = a$ descriptor
                ld      c,(iy+SHB_P)
                ld      b,(iy+SHB_P+1)      ; BC = p
                call    she_dest
                push    hl
                pop     iy                  ; IY = b$ descriptor (she_instr_op
                                            ; saved the block's)
                ld      a,(ix+1)
                ld      (ISRCH_A),a
                ld      a,(ix+2)
                ld      (ISRCH_A+1),a       ; ISRCH_A = a$'s CURRENT body base
                ld      a,(iy+1)
                ld      (ISRCH_B),a
                ld      a,(iy+2)
                ld      (ISRCH_B+1),a       ; ISRCH_B = b$'s CURRENT body base
                ld      a,(iy+0)            ; A = len_b
                or      a
                jr      nz,sis_nonempty
                ; --- empty b$: result = p when p <= len_a, else 0 ---
                ; The VG-8020's rule (R-INSTR-EMPTY, docs/keywords/INSTR.md):
                ; INSTR(7,"ABCABC","") is 0, INSTR("","") is 0.
                ; p >= 1 (eval_pos_arg).
                ld      a,(ix+0)            ; len_a
                inc     b
                dec     b
                jr      nz,sis_empty_zero   ; p >= 256: past any a$
                cp      c
                jr      c,sis_empty_zero    ; len_a < p
                ld      a,c                 ; p
                jr      sis_empty_result
sis_empty_zero:
                xor     a
sis_empty_result:
                ld      l,a
                ld      h,0                 ; HL = the result (she_instr_op stores it)
                ret
sis_nonempty:
                ; max_start is an unsigned byte (up to 255), so "b$ longer than a$"
                ; is the carry of the subtraction, not a sign test. With len_b >= 1,
                ; len_a - len_b + 1 is 1..255 and cannot wrap to 0.
                ; Evidence: scratchpad/instr128_before.out.
                ld      a,(ix+0)            ; len_a
                sub     (iy+0)              ; A = len_a - len_b
                jr      c,sis_zero          ; b$ longer than a$ -> no room
                inc     a                   ; A = max_start, 1..255
                ld      d,a                 ; D = max_start
                ld      a,b
                or      a
                jr      nz,sis_zero         ; p >= 256 > max_start -> no match
                ld      a,c                 ; A = p
                cp      d
                jr      z,sis_outer         ; p == max_start
                jr      c,sis_outer         ; p < max_start
                jr      sis_zero            ; p > max_start
sis_outer:
                ld      c,a                 ; C = start (1-based)
                ld      hl,(ISRCH_A)
                ld      b,0
                add     hl,bc               ; HL = a$-body + start
                dec     hl                  ; HL = apos: start is 1-based and
                                            ; ISRCH_A is the BODY base, so the byte at
                                            ; position `start` is body+(start-1)
                ld      de,(ISRCH_B)        ; DE = b$-body = bpos
                ld      b,(iy+0)            ; B = len_b (inner-loop counter)
sis_cmp:
                ld      a,(de)
                cp      (hl)
                jr      nz,sis_next
                inc     hl
                inc     de
                djnz    sis_cmp
                ld      l,c                 ; full match -> result = start
                ld      h,0
                ret
sis_next:
                ld      a,c                 ; A = start
                inc     a                   ; start++
                jr      z,sis_zero          ; past 255: the last start (max_start 255)
                                            ; failed. Without this the start wraps
                                            ; to 0 and compares the byte before a$'s
                                            ; body
                                            ; Evidence: scratchpad/instr128_knife.py.
                push    af
                ld      a,(ix+0)
                sub     (iy+0)
                inc     a                   ; A = max_start (recomputed)
                ld      d,a
                pop     af                  ; A = start (restored)
                cp      d
                jr      z,sis_outer
                jr      c,sis_outer
sis_zero:
                ld      hl,0
                ret

; --- sh_var_store: op=12 handler -- the LET-into-a-`$`-var store -------------
; (reached from basic/vars.asm ssk_store).
; in: SH_SRC = source descriptor address (STABLE), SH_DEST = the destination
; STRTAB slot's [len][ptr] field address. heap_alloc(source length) + copy +
; write, like aeng_copy_str (sub/arrays.asm) for the array-element case:
; value-copy semantics, a fresh body per store, no aliasing.
; SH_ERR: 0 ok / 1 Out of memory. Clobbers A, B, C, D, E, H, L.
sh_var_store:
    IF CLEARPOOL
                ; --- adopt a temp's body instead of copying it -------------
                ; A temp-descriptor-stack entry uniquely owns its body and is
                ; discarded at the statement boundary, so copying would charge
                ; the pool twice for one string; the reference charges once
                ; (`CLEAR 100 : A$=STRING$(100,"A")` is accepted and leaves
                ; FRE("") at exactly 0).
                ;
                ; Value-copy semantics hold: the body has one owner before (the
                ; temp) and one after (the variable). The temp's descriptor is
                ; zeroed so it stops being a GC root; otherwise one body would have
                ; two roots and the compaction sweep would relocate it twice.
                ; A non-temp source (var slot, array element, RVDESC) takes the
                ; copy path below.
                call    sh_src_is_temp
                jr      nc,svs_copy
                call    she_src
                ld      e,(iy+SHB_DEST)
                ld      d,(iy+SHB_DEST+1)
                ld      bc,3
                ldir                        ; dest := [len][ptr] verbatim
                call    she_src
                ld      (hl),0              ; temp.len = 0
                inc     hl
                ld      (hl),0
                inc     hl
                ld      (hl),0              ; temp.ptr = 0 -> no longer a root
                jr      svs_ok              ; SH_ERR = 0
svs_copy:
    ENDIF
                call    she_src
                ld      a,(hl)              ; source length
                call    heap_alloc          ; -> CF+HL=new body / CF clear=OOM
                jr      nc,svs_oom
                push    hl                  ; guard new body ptr            [BODY]
                call    she_src         ; re-fetch source desc (stable addr)
                pop     de                  ; DE = new body ptr               [ ]
                push    de                  ; re-guard it                     [BODY]
                call    str_body_copy       ; HL=source(desc), DE=body -> copies
                                            ; the source's CURRENT length fresh
                call    she_src
                ld      a,(hl)              ; length (re-read; unchanged)
                call    she_dest
                ld      (hl),a              ; dest.len
                inc     hl
                pop     de                  ; DE = body ptr (guarded above)    [ ]
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; dest.ptr := the new heap body
svs_ok:
                xor     a
                jr      svs_ser
svs_oom:
                ld      a,1
svs_ser:
                jp      she_seterr_ret

; --- sh_val_parse: op=13 handler -- VAL's number parser ----------------------
; (reached from basic/str-engine.asm str_val_parse; pure RAM work on the string
; at (STRPTR)). Parses the leading number of (STRPTR)'s body: an integer ->
; SH_PTR (0 if no digits), anything else through tk_float, and `&H`/`&O`/`&B`
; literals, which can set SH_ERR. Clobbers A,B,C,D,E,H,L.
; --- sh_val_scr: op=19 -- the same parse over STRSCR's field ------------------
; INPUT's numeric targets (console and INPUT #) read the typed / file field into
; STRSCR = [len][bytes] and need VAL's reading of it. The field is not a string
; descriptor, so this entry decodes [len][bytes] itself and joins the body below.
; SH_SRC then says where the number ended, for the console's strictness test
; (`1-2` and `&H1G` are ?Redo on the VG-8020).
; Evidence: scratchpad/inpnum_run2.out.
sh_val_scr:
                ld      hl,STRSCR
                ld      b,(hl)              ; B = the field's length
                inc     hl                  ; HL = its first byte
                jr      svp_body

sh_val_parse:
                ld      hl,(STRPTR)
                ld      b,(hl)              ; B = byte count
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = ptr (body)
                ex      de,hl               ; HL = body cursor
svp_body:
                xor     a
                ld      (iy+SHB_VTYPE),a          ; 0 = "the answer is the integer in
                                            ; SH_PTR"; every early exit below
                                            ; (empty, bare sign, base literal)
                                            ; inherits it, and only the float
                                            ; decode overwrites it
                ; --- publish the body's END as tk_float's bound ---------------
                ; A string body is not 0-terminated, so the crunch would run off
                ; it. TKVALEND is a position, not a counter, because tkf_fetch's
                ; callers rewind across a blank run they decide not to consume
                ; (docs/spec-basic-valfloat.md §2). 0 means unbounded, and a heap
                ; body is never at address 0.
                push    hl
                ld      d,0
                ld      e,b
                add     hl,de
                ld      (TKVALEND),hl       ; one past the last body byte
                call    she_putp         ; where the number ended: the end unless
                                            ; a scan below stops short (tk_float,
                                            ; a base literal)
                pop     hl
                ld      de,0                ; the "no number here" answer
                ld      c,e                 ; C bit0 = negative flag
svp_sp:
                ld      a,b
                or      a
                jp      z,svp_done          ; `jp` for reach: both empty-answer arms
                                            ; are too far from the tail for `jr`
                ld      a,(hl)
                cp      ' '
                jr      nz,svp_sign
                inc     hl
                dec     b
                jr      svp_sp              ; skip leading spaces
svp_sign:
                ; --- `&H` / `&O` / `&B` base literals ------------------------
                ; Measured on both references:
                ;   &HFF &hff &HFFZZ "  &HFF" -> 255   (stop at the first invalid
                ;                                       digit; case-insensitive)
                ;   &O17 -> 15    &B101 -> 5
                ;   &HFFFF -> -1        (the accumulator is signed int16)
                ;   &H1FFFF -> ERR 6    (overflow past 16 bits)
                ;   &H &HZZ &O9 &B2 -> 0 (a prefix with no valid digit is zero,
                ;                         not an error)
                ;   & and &17 -> ERR 2  ('&' not followed by H/O/B)
                ;   -&H10 -> 0          (a sign before a base literal does not
                ;                        apply: the '&' test comes before the sign
                ;                        one, so a leading '-' consumes itself and
                ;                        the digit scan then meets '&' and stops)
                ; The scan is length-bounded by B, like the decimal path, so it
                ; cannot run off the end of a body that is not 0-terminated.
                cp      '&'
                jp      z,svp_base
                cp      '-'
                jr      nz,svp_plus
                ld      c,1                 ; negative
                inc     hl
                dec     b
                jr      svp_flt
svp_plus:
                cp      '+'
                jr      nz,svp_flt
                inc     hl
                dec     b
; --- the number itself is the tokeniser's scanner (tk_float) -------------------
; Fractions, exponents, embedded blanks and values past int16 are all handled in
; tk_float, so VAL calls it rather than keeping a second copy.
;
; The scratch goes on the stack, where nothing can alias it: the emitted token
; needs at most 9 bytes (DBL_TOKEN + 8), and TOKBUF, DETOKBUF and FOUTBUF are all
; owned elsewhere. It is written and read inside one call, tk_float's own pushes
; go below SP, and an interrupt lands below them. See docs/spec-basic-valfloat.md
; §4a.
; It must be decoded before it is released: once SP moves back up the bytes are
; above SP, where the next interrupt overwrites them.
; Evidence: scratchpad/val_probe.py.
svp_flt:
                ld      a,b
                or      a
                jp      z,svp_done          ; a bare sign, or nothing left -> 0
                xor     a
                ld      (TKOVF),a           ; the reject flag is ours to read: only
                                            ; `tokenise` clears it, and VAL does
                                            ; not go through tokenise
                push    bc                  ; the sign, across tk_float
                ex      de,hl               ; DE = source cursor
                ld      hl,-10
                add     hl,sp
                ld      sp,hl               ; 10 bytes of scratch AT SP
                ex      de,hl               ; HL = source cursor, DE = emit dest
                call    tk_float
                call    she_putp         ; tk_float's stop (tkf_done hands the
                                            ; source cursor back in HL)
                ld      a,(TKOVF)
                or      a
                jr      nz,svp_frel         ; refused: nothing was emitted, so the
                                            ; scratch holds stale stack bytes and
                                            ; decoding would read a float type out
                                            ; of garbage
                ld      hl,0
                add     hl,sp               ; HL -> the emitted token
                call    svp_token           ; -> DE = int16, or FAC/FACTYP/SH_LEN
svp_frel:
                ld      hl,10
                add     hl,sp
                ld      sp,hl               ; scratch released
                pop     bc                  ; C bit0 = negative
                ld      a,(TKOVF)
                or      a
                jp      nz,svp_bovf         ; `VAL("1E99")` -> Overflow on both
                                            ; references, the same ERR 6 the base
                                            ; literal's own overflow raises
                ld      a,(iy+SHB_VTYPE)
                or      a
                jr      z,svp_fin           ; an integer: the sign path below
                ; a float: the sign is a bit, and value 0 is exempt -- the same
                ; rule as flt_neg in basic/float.asm, which is not callable from
                ; here (main low region, invisible to a page-0 tenant).
                bit     0,c
                jr      z,svp_fok
                ld      a,(FAC)
                or      a
                jr      z,svp_fok
                xor     $80
                ld      (FAC),a
svp_fok:
                xor     a
                jp      she_seterr_ret

; --- svp_token: decode the token tk_float emitted at (HL) -------------------
; out: SH_LEN = 0 and DE = the int16 value, or SH_LEN = FACTYP (4/8) with FAC
; holding the value bytes -- the state basic/expr.asm's ev_f_float leaves, so the
; glue's flt_to_int16 finishes the job the same way.
; Clobbers A,B,C,D,E,H,L.
svp_token:
                ld      a,(hl)
                inc     hl
                cp      SNG_TOKEN
                jr      z,svp_t_sng
                cp      DBL_TOKEN
                jr      z,svp_t_dbl
                ld      de,0
                cp      INT2_TOKEN
                jr      z,svp_t_w
                cp      INT1_TOKEN
                jr      z,svp_t_b
                sub     INT_DIGIT_BASE      ; $11..$1A -> the value 0..9
                ld      e,a
                ret
svp_t_b:
                ld      e,(hl)              ; $0F,<byte>
                ret
svp_t_w:
                ld      e,(hl)              ; $1C,<word LE>
                inc     hl
                ld      d,(hl)
                ret
svp_t_dbl:
                ld      c,8
                jr      svp_t_f
svp_t_sng:
                ld      c,4
svp_t_f:
                ld      a,c
                ld      (iy+SHB_VTYPE),a          ; the marker IS the FACTYP value
                ld      (FACTYP),a
                ld      b,0
                ld      de,FAC
                ldir
                ret

svp_fin:
                bit     0,c
                jr      z,svp_done          ; non-negative -> DE is the value
                ld      hl,0
                or      a
                sbc     hl,de               ; HL = -DE
                ex      de,hl               ; DE = negated value
svp_done:
                xor     a                   ; SH_ERR = 0
svp_vint:                                   ; (svp_berr: A = its error code, DE = 0)
                ld      (iy+SHB_VINT),e
                ld      (iy+SHB_VINT+1),d
                jp      she_seterr_ret

; --- the base-literal scan --------------------------------------------------
; in:  HL = cursor ON the '&', B = bytes remaining.
; Registers are reassigned for this path: DE = cursor, HL = accumulator (the
; accumulate is a shift loop and `add hl,hl` is the only 16-bit shift the Z80
; has).
; C = (shift count << 4) | max digit value: hex $4F, octal $37, binary $11.
; The base is a power of two, so `acc = acc*base + digit` is a shift then an OR,
; because the digit is always < base.
svp_base:
                ex      de,hl               ; DE = cursor, HL = free
                ld      hl,0                ; HL = accumulator
                inc     de
                dec     b
                jr      z,svp_amperr        ; a bare '&' -> ERR 2
                ld      a,(de)
                and     $DF                 ; upcase (h/o/b); a digit becomes junk,
                                            ; which is what we want -- '&17' is an
                                            ; error, not octal
                ld      c,$4F               ; hex:    shift 4, max digit 15
                cp      'H'
                jr      z,svp_bpfx
                ld      c,$37               ; octal:  shift 3, max digit 7
                cp      'O'
                jr      z,svp_bpfx
                ld      c,$11               ; binary: shift 1, max digit 1
                cp      'B'
                jr      z,svp_bpfx
                ; The SH_ERR codes are written out, not derived from the MSX error
                ; numbers by an offset.
svp_amperr:
                ld      a,4                 ; SH_ERR 4 -> FPERR 4 -> ERR 2 (syntax)
                jr      svp_berr
svp_bovf:
                ld      a,5                 ; SH_ERR 5 -> FPERR 1 -> ERR 6 (overflow)
svp_berr:
                ld      de,0
                jr      svp_vint            ; SH_VINT = 0, SH_ERR = A
svp_bpfx:
                inc     de
                dec     b
svp_bloop:
                ld      a,b
                or      a
                jr      z,svp_bfin
                ld      a,(de)
                cp      '0'
                jr      c,svp_bfin
                cp      '9'+1
                jr      c,svp_bdec
                and     $DF                 ; upcase a-f
                cp      'A'
                jr      c,svp_bfin
                cp      'F'+1
                jr      nc,svp_bfin
                sub     'A'-10              ; A = 10..15
                jr      svp_bval
svp_bdec:
                sub     '0'                 ; A = 0..9
svp_bval:
                ; A = digit value; B = bytes remaining, C = packed(shift<<4|max).
                ; C must survive the whole loop (the max is checked on every digit),
                ; so the pair is pushed and B is freed to hold the digit across the
                ; shifts.
                push    bc                  ; [count|packed]
                ld      b,a                 ; B = digit
                ld      a,c
                and     $0F                 ; A = max digit for this base
                cp      b
                jr      c,svp_bpopfin       ; max < digit -> out of range: STOP, and
                                            ; that is a value, not an error (&O9 = 0)
                ld      a,c
                rrca
                rrca
                rrca
                rrca
                and     $0F
                ld      c,a                 ; C = shift count (packed is safe on the stack)
svp_bsh:
                add     hl,hl               ; acc <<= 1, watching for 16-bit overflow
                jr      c,svp_bovfpop
                dec     c
                jr      nz,svp_bsh
                ld      a,b                 ; A = digit
                or      l                   ; digit < base, so OR == ADD here
                ld      l,a
                pop     bc                  ; count|packed both restored
                inc     de
                dec     b
                jr      svp_bloop
svp_bovfpop:
                pop     bc
                jr      svp_bovf
svp_bpopfin:
                pop     bc
svp_bfin:
                ld      (iy+SHB_SRC),e         ; the base scan's stop (DE is its
                ld      (iy+SHB_SRC+1),d
                                            ; cursor on this path)
                ex      de,hl               ; DE = accumulator (the value)
                jr      svp_done            ; SH_VINT = DE, SH_ERR = 0
