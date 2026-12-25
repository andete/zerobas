; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; overflow/strheap.asm — the string heap engine, an overflow ROM page-0 tenant
; (docs/spec-basic-arrays-slice4a-string-heap.md §4/§5/§9). Own design from
; the spec and black-box measurement; no disassembly (overflow/PROVENANCE.md).
;
; A compacting string heap sharing the low free RAM span with the array
; region: arrays grow UP from ARYTAB, the heap grows DOWN from the ceiling
; MEMSIZ via the sysvar FRETOP, the last free byte. The collision test is the single
; invariant STREND <= FRETOP, STREND being the first free byte above the arrays.
; The other variables lie below ARYTAB.
;
; Every string descriptor is a uniform 3-byte [len:1][ptr:2] triple: a `$`-var
; STRTAB slot's tail, a string array element, a temp-descriptor-stack entry.
; `ptr` points into the heap (FRETOP+1 .. MEMSIZ) or elsewhere (a token-stream literal,
; STRSCR, STR_EMPTY, FLD_DESC, a FIELDed variable's slice of its channel
; record). Only a ptr inside it makes a body a GC root candidate;
; anything else is stable and untouched by GC (spec §5.2). A length-0
; descriptor's ptr is by convention 0, so the len==0 check alone excludes it
; from root consideration. (`FIELD #1,0 AS A$` keeps a record pointer at length
; 0; harmless, since the len==0 check never reads it.)
;
; --- why an overflow ROM tenant ---
; The collector, the searches and the parses are pure-RAM work: no BIOS, low-region or
; main-ROM touch. Dispatched through the ovf_call
; ABI (IX=OVF_ENTRY_BASE_P0+3*OVF_IDX_STRHEAP) with args/results in the
; SH_* param block (basic/sysvars.inc).
;
; --- GC: sort-then-sweep (spec §5) ---
; The reference collector is O(n^2): it rescans all descriptors for the highest
; unmoved body, once per body. Here the live-body root descriptors are
; enumerated into a transient buffer, sorted by heap address (in-place shell
; sort, Knuth 3k+1 gaps, O(n^1.5)), and one address-ordered sweep moves each
; body once. GC changes only timing, never a program's results. No permanent
; RAM.
;
; The 2N-byte sort buffer lives in the variable free area above STREND, under
; the stack (see strheap_gc). When it does not fit, gc_slow does an in-place
; O(n^2) selection compaction that needs no buffer.


; --- strheap_engine: the tenant entry point (OVF_IDX_STRHEAP) -----------
; Runs the operation in the block's OP (SHOP_*, basic/sysvars.inc).
; Clobbers everything (tenant convention).
; Evidence: tools/check_tenant_closure.py.
strheap_engine:
                ; Interrupts stay live for every op. ovf_call enters tenants under DI,
                ; and a GC or long copy under DI would miss VBLANKs (TIME drifts,
                ; typed keys are lost). This is a page-0 tenant, so an IRQ takes the
                ; $0038 trampoline (overflow/overflow.asm) back to the BIOS ISR, which touches
                ; only the PSG, the PLAY queues, KEYBUF and trap flags, never a
                ; string body or descriptor; every SP frame below is reserved under
                ; SP, as an IRQ needs. Trampoline contract
                ; (docs/spec-basic-overflow-rom-trampoline.md §2.2): EI after entry, DI
                ; before ret, so CALSLT's slot transitions stay interrupts-off;
                ; hence the call.
                ; Evidence: evidence/gcdi_before.out.
                ei
                call    she_dispatch
                di
                ret
she_dispatch:
                ; Jump table on SH_OP. No handler reads HL / DE / BC on entry (each
                ; loads its arguments from the block), so clobbering them is free.
                ; There is no range check.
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
                ; z80flow: table she_table 3
                jp      (hl)
she_table:
                dw      she_gc              ; SHOP_GC
                dw      sh_mid_store        ; SHOP_MID (sets SH_ERR: 0 ok / 3 range)
                dw      sh_free_gap         ; SHOP_FRE
; --- the parameter block -----------------------------------------------------
; basic/str-engine.asm's `sh_go` pushes BC, DE, HL and then a word whose high
; byte is the op and low byte the caller's L, and passes the block's address in
; HL; the tenant keeps it in IY for the whole op. One slot per cell, for every
; op (cells that share a slot are never live in the same op):
;   +0 LEN (the caller's L)          +1 OP in, ERR out (sh_go's A)
;   +2 SRC in / PTR out (HL)         +4 DEST (DE)
;   +6 NUM (BC)                  +8 sh_go's return address
;   +10 START, +11 COUNT (pushed by the caller before `call sh_go`: SHOP_MID)
; IY is the block.
SHB_OP          equ     1
SHB_ERR         equ     1
SHB_SRC         equ     2
SHB_PTR         equ     2
SHB_DEST        equ     4
SHB_NUM         equ     6
SHB_START       equ     10
; she_src / she_dest / she_putp: HL <- SRC, HL <- DEST, PTR <- HL. Flags and every other register kept.
she_src:
                ld      l,(iy+SHB_SRC)
                ld      h,(iy+SHB_SRC+1)
                ret
she_dest:
                ld      l,(iy+SHB_DEST)
                ld      h,(iy+SHB_DEST+1)
                ret
she_putp:
                ld      (iy+SHB_PTR),l
                ld      (iy+SHB_PTR+1),h
                ret
; she_seterr_ret: the shared `ld (iy+SHB_ERR),a / ret` tail; jump here.
she_seterr_ret:
                ld      (iy+SHB_ERR),a
                ret
she_gc:
                call    strheap_gc
                ld      hl,(FRETOP)
                jr      she_put0            ; SH_PTR = FRETOP, SH_ERR = 0
she_put0:
                call    she_putp
                xor     a
                jr      she_seterr_ret
; --- strheap_gc: O(n^1.5) sort-then-sweep compaction (spec §5) --------------
; Enumerate the live heap-body root descriptors into a transient buffer, sort
; them by heap address (in-place shell sort), then do one
; address-ordered compaction sweep. Descriptors carry no per-body header, so
; location/length live only in the owning descriptor throughout.
;
; Value-copy semantics give every live string its own body (every
; store copies), so the root ptrs are distinct and the
; sweep moves each body exactly once. A non-heap ptr (literal, STR_EMPTY,
; RVDESC over STRSCR, FLD_DESC, a FIELDed variable's pointer into its channel
; block) lies outside [OLD_FRETOP,C), is skipped by the range test and is never
; a root (§5.2).
;
; Own scratch frame on the stack (IX-addressed, 22 bytes); the 2N-byte
; descriptor-address sort buffer is in the variable free area (Phase C):
;   +0 OLD_FRETOP  +2 CEIL(C)  +4 N  +6 BASE  +8 DEST  +10 GAP2/CURSOR
;   +12 the sort's END  +16 BEST_DESC (gc_slow)  +20 MODE(1)
; (+10 is the FILL cursor during enumeration and the gap in bytes during the sort.)
; Clobbers A,B,C,D,E,H,L,IX. Preserves IY, the op's block.
strheap_gc:
                ld      hl,-22
                add     hl,sp
                ld      sp,hl               ; reserve the 22-byte frame
                push    hl
                pop     ix                  ; IX = frame base
                ld      hl,(FRETOP)
                inc     hl                  ; FRETOP is the last free byte
                ld      (ix+0),l
                ld      (ix+1),h            ; OLD_FRETOP: the lowest body
                ld      hl,(MEMSIZ)
                inc     hl                  ; C, behind the pool's last byte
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
                ; N==0 (empty heap) -> FRETOP = MEMSIZ, nothing to move.
                ld      a,(ix+4)
                or      (ix+5)
                jr      z,sg_finish
                ; --- Phase C: the sort buffer (2N B) --------------------------
                ; The array goes in the variable free area [STREND, SP): the stack
                ; descends from the pool frontier toward the arrays, so the bottom of
                ; that gap is idle during a collection. It needs 2N B plus
                ; CTL_STACK_MARGIN of headroom under the live SP; failing that,
                ; gc_slow (in-place O(n^2), no buffer). sg_shellsort is 16-bit
                ; throughout, so N has no cap.
                ld      hl,(STREND)         ; HL = the first free byte above the arrays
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
sg_finish:
                ; --- Phase G: publish FRETOP, the byte below DEST (MEMSIZ if nothing is
                ; live), free the frame ---
                ld      l,(ix+8)
                ld      h,(ix+9)
                dec     hl
                ld      (FRETOP),hl
                ld      hl,22
                add     hl,sp
                ld      sp,hl               ; free the 22-byte frame
                ret
; --- gc_slow: O(n^2) selection compaction, no buffer ---
; Fallback when the variable free area cannot hold the 2N-byte sort array under
; the live SP. Repeatedly walks all roots (MODE=2) to find the highest-ptr body
; not yet compacted, moves it up to DEST, until none remain. Correct for any n;
; slower. Moves with sg_move_one. BEST_PTR is frame +6 (the BASE slot) and
; BEST_DESC +16 (the GAP slot); both are unused in this path. Frees only the 22-byte frame.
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
                jr      z,sg_finish         ; no unprocessed root -> done
                ld      c,(ix+16)
                ld      b,(ix+17)           ; BC = BEST_DESC
                call    sg_move_one         ; move its body to DEST, fix ptr, DEST-=n
                jr      gcs_outer

; --- sg_move_one: BC = descriptor address -> move its heap body up to DEST ---
; (frame +8), set the descriptor's ptr to the new location, and DEST -= n.
; Overlap-safe (new_dest >= body, so LDDR). Used by the shell-sort sweep and by
; gc_slow. Clobbers A,B,C,D,E,H,L.
sg_move_one:
                ld      h,b
                ld      l,c
                ld      c,(hl)
                ld      b,0                 ; BC = n, never 0: an empty string is no root
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = body
                push    hl                  ; [the pointer's high byte]
                ld      l,(ix+8)
                ld      h,(ix+9)
                ex      de,hl               ; DE = DEST
                add     hl,bc               ; HL = the body's end
                or      a
                sbc     hl,de
                add     hl,de               ; keeps Z
                jr      z,smo_inplace
                dec     hl
                dec     de
                lddr
                inc     de                  ; DE = the new place
                jr      smo_fixup
smo_inplace:
                or      a
                sbc     hl,bc
                ex      de,hl               ; DE = body
smo_fixup:
                ld      (ix+8),e
                ld      (ix+9),d            ; DEST
                pop     hl
                ld      (hl),d
                dec     hl
                ld      (hl),e
                ret

; --- sg_walk: visit every live root descriptor, calling sg_visit (HL = descaddr) ---
; (root set: docs/spec-basic-arrays-slice4c-string-scalar-unification.md §5.2)
; Roots: the scalar chain, string-array elements, DEF FN slots and the temp
; descriptor stack. Preserves IX (the strheap_gc frame). Clobbers A,B,C,D,E,H,L
; (+ sg_visit's).
sg_walk:
                ld      hl,(VARTAB)
                ld      de,(ARYTAB)
                call    sg_walk_vars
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
; --- sg_walk_fnframe: the formals of the running FN call, then those of the calls it interrupted ---
; A string formal's body is otherwise reachable from nothing the collector walks. A saved block is
; [the next saved block:2][a copy of FN_BASE..: FN_FEND, the other cells and then its formals], on the stack.
; Evidence: docs/spec-deffn-gcroot.md.
sg_walk_fnframe:
                ld      hl,FN_PAREA
                ld      a,(FN_FEND)
                ld      e,a
                ld      d,h
                call    sg_walk_vars        ; empty when no FN call is running
                ld      hl,(FNSP)
sgw_fnf_lp:
                ld      a,h
                or      l
                ret     z
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl
                push    de                  ; [the next saved block]
                ld      a,(hl)              ; its FN_FEND
                sub     low FN_PAREA
                ld      de,FN_CELLS
                add     hl,de               ; HL = its first formal
                ld      e,a
                ex      de,hl
                add     hl,de
                ex      de,hl               ; DE = the block's end
                call    sg_walk_vars
                pop     hl
                jr      sgw_fnf_lp
; --- sg_walk_vars: visit the string descriptors of the variables from HL up to DE ---
sg_walk_vars:
                or      a
                sbc     hl,de
                add     hl,de
                ret     nc
                push    de
                ld      a,(hl)              ; the type, which is the value's size
                push    af
                inc     hl
                inc     hl
                inc     hl
                cp      3
                call    z,sg_visit
                pop     af
                pop     de
                add     a,l
                ld      l,a
                jr      nc,sg_walk_vars
                inc     h
                jr      sg_walk_vars
; --- sg_walk_arrays: visit every element of every string array -----------------
sg_walk_arrays:
                ld      hl,(ARYTAB)
sgw_ar_lp:
                ld      de,(STREND)
                or      a
                sbc     hl,de
                add     hl,de
                ret     nc
                ld      a,(hl)
                inc     hl
                inc     hl
                inc     hl
                ld      e,(hl)
                inc     hl
                ld      d,(hl)
                inc     hl                  ; DE = the length of the rest
                push    hl
                add     hl,de
                ex      (sp),hl             ; [the next array]
                cp      3
                jr      nz,sgw_ar_next
                ld      e,(hl)              ; the number of dimensions, 2 bytes each
                ld      d,0
                inc     hl
                add     hl,de
                add     hl,de               ; HL = the first element
sgw_ar_elem:
                pop     de
                push    de
                or      a
                sbc     hl,de
                add     hl,de
                jr      nc,sgw_ar_next
                call    sg_visit            ; keeps HL
                inc     hl
                inc     hl
                inc     hl
                jr      sgw_ar_elem
sgw_ar_next:
                pop     hl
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

; --- sg_shellsort: in-place shell sort, gaps n/3+1 down to 1 ---
; Sorts the N-element descriptor-address array at BASE (frame +4 N, never 0; +6 BASE)
; ascending by each element's ptr (word at descaddr+1). An element sinks by swaps with the
; one a gap below it.
; Frame: gap in bytes +10, the array's end +12. Clobbers A,B,C,D,E,H,L.
sg_shellsort:
                ld      l,(ix+4)
                ld      h,(ix+5)
                push    hl                  ; [the gap before the first: N]
                add     hl,hl
                ld      e,(ix+6)
                ld      d,(ix+7)
                add     hl,de
                ld      (ix+12),l
                ld      (ix+13),h           ; END = BASE + 2N
sgs_gaploop:
                pop     hl
                ; gap := gap/3 + 1, by shift and subtract
                xor     a                   ; A = running remainder
                ld      b,16
sgd3_lp:
                add     hl,hl
                rla
                cp      3
                jr      c,sgd3_no
                sub     3
                inc     l
sgd3_no:
                djnz    sgd3_lp
                inc     hl
                push    hl                  ; [gap]
                add     hl,hl
                ld      (ix+10),l
                ld      (ix+11),h           ; the gap in bytes
                ld      e,(ix+6)
                ld      d,(ix+7)
                ex      de,hl               ; HL = P = BASE
sgs_outer:
                ; P and the element a gap above it, while that one is in the array
                push    hl                  ; [gap][P]
                ld      e,(ix+10)
                ld      d,(ix+11)
                add     hl,de
                ld      a,l
                sub     (ix+12)
                ld      a,h
                sbc     a,(ix+13)
                pop     hl
                jr      nc,sgs_passdone
                push    hl                  ; [gap][P]
sgs_inner:
                ; HL = Q, DE = the gap in bytes
                push    hl                  ; [gap][P][Q]
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC = the lower descriptor
                add     hl,de
                push    hl                  ; [gap][P][Q][upper slot + 1]
                ld      a,(hl)
                dec     hl
                ld      l,(hl)
                ld      h,a                 ; HL = the upper descriptor
                inc     hl
                inc     bc
                ld      a,(bc)
                ld      e,a
                ld      a,(hl)
                sub     e
                inc     hl
                inc     bc
                ld      a,(bc)
                ld      e,a
                ld      a,(hl)
                sbc     a,e                 ; CF: the upper body lies below the lower one
                jr      nc,sgs_inorder
                dec     hl
                dec     hl
                dec     bc
                dec     bc
                ex      de,hl
                pop     hl
                ld      (hl),b
                dec     hl
                ld      (hl),c
                pop     hl                  ; [gap][P]
                ld      (hl),e
                inc     hl
                ld      (hl),d
                dec     hl                  ; swapped; HL = Q
                ld      e,(ix+10)
                ld      d,(ix+11)
                or      a
                sbc     hl,de               ; the next one down, while it is in the array
                ld      a,l
                sub     (ix+6)
                ld      a,h
                sbc     a,(ix+7)
                jr      nc,sgs_inner
                jr      sgs_next
sgs_inorder:
                pop     hl
                pop     hl
sgs_next:
                pop     hl                  ; P
                inc     hl
                inc     hl
                jr      sgs_outer
sgs_passdone:
                pop     hl                  ; the gap
                push    hl
                dec     hl
                ld      a,h
                or      l
                jr      nz,sgs_gaploop
                pop     hl                  ; gap 1 was the last pass
                ret

; --- sh_free_gap: SHOP_FRE, the FRE("") value (docs/spec-basic-binfre.md §4) -
; -> SH_PTR = the number of bytes still allocatable; SH_ERR = 0 always.
;
; FRETOP - STKTOP, the test str_room (basic/strmake.asm) makes, so FRE cannot drift from
; what an allocation will accept.
sh_free_gap:
                ; Compact first: the heap is a bump allocator that only collects on a
                ; collision, so FRETOP still counts every dead temp (`A$=STRING$(100,"A")`
                ; leaves 200 bytes of garbage). The reference recovers a dropped string
                ; at the next FRE(s$).
                call    strheap_gc
                ld      de,(STKTOP)
                ld      hl,(FRETOP)
                or      a
                sbc     hl,de               ; HL = FRETOP - STKTOP
                jr      nc,sfg_have
                ld      hl,0                ; a full heap must read 0, never negative
sfg_have:                                   ; common tail: SH_PTR = HL, SH_ERR = 0
                call    she_putp
                xor     a
                jp      she_seterr_ret

; --- sh_mid_store: SHOP_MID -- the MID$ statement's store ----------------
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
