; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sub/arrays.asm — BASIC numeric + string array engine and the scalar-variable
; region, a sub-ROM page-0 tenant. The split and the
; string slots were specified in docs/spec-basic-arrays-slice3-strings.md §4/§5.1. The array
; semantics (auto-dim to 10, base 0, subscript range/error dispositions) follow
; the public MSX-BASIC language reference and the VG-8020 black-box capture
; (docs/keywords/DIM.md). The descriptor byte layout is zerobas's own design
; (below), as VARTAB/STRTAB are -- never ROM disassembly.
;
; --- descriptor layout ------------------------------------------------------
;   +0  name0  : 1    upcased first char (0 = the terminator sentinel)
;   +1  name1  : 1
;   +2  type   : 1    2/4/8 (int/single/double) or 1 (string), from
;                     suffix/DEFtbl
;   +3  ndim   : 1    dimension count (>=1; no cap)
;   +4  stride : 2    cached total descriptor size in bytes (6+2*ndim+elsize*
;                     count); ary_find's skip-walk reads it instead of
;                     re-deriving it each step
;   +6  bound0 : 2    inclusive upper subscript of dim 0 (LE)  ] ndim of these
;       ...             ...
;       element data : elsize*Pi(boundK+1) bytes, zero-filled on alloc
; elsize = elsize_from_type(type): the type itself for numeric (2/4/8), 3 for
; a string (type=1: a [len][ptr] slot pointing at a heap body). Element order
; is column-major (first subscript varies fastest):
; off(i0,i1,..) = i0 + (b0+1)*(i1 + (b1+1)*(i2 + ...)), elem_addr =
; data_start + off*elsize.
;
; --- allocator: ARYBASE derived, no stored ARYEND ---------------------------
; ARYBASE is derived, never stored: (PRGEND)+2, the first byte after the
; stored program's own $0000 terminator (PRGEND is a main-ROM sysvar, read
; directly here as plain RAM). "ARYEND" is a 2-byte $0000 sentinel at the tail
; of the packed descriptor list -- the same "name0==0 marks the end"
; convention var_find_typed/str_find (vars.asm) use. ary_reset
; (basic/arrays.asm) rewrites that sentinel at PRGEND+2 whenever the program
; area is rebased.
;
; --- scalar variables share this tenant (ops 4 and 5) -----------------------
; The same engine also owns the scalar-variable region [PRGEND+2, ARYTAB): op 4
; (aeng_scalar_find) finds a scalar without creating it and op 5
; (aeng_scalar_alloc) finds or inserts one, shifting the array region up. Both
; go through scv_find / scv_alloc, and fn_shadow_find lets the formal parameters
; of an FN call in progress shadow a variable of the same name first.
;
; --- why this is a sub-ROM tenant -------------------------------------------
; The resolver/allocator is a pure-RAM operation (array-area walk, offset
; arithmetic, alloc, bound checks) that needs neither main's `eval` (page-0
; low region, switched out while this page-0 tenant runs) nor main's page-1
; body, so it runs as page-0 tenant index SUBROM_IDX_ARY (sub/equates.inc),
; dispatched via the standard subrom_call ABI (IX=SUBROM_ENTRY_BASE_P0+3*index;
; args/results marshalled in the ARY_* param block, basic/sysvars.inc (ARY_OP..ARY_ERR);
; under DI; CALSLT clobbers all registers). basic/arrays.asm keeps the parts
; that must see main's eval/var machinery: parsing bound/subscript lists and
; the FAC<->element copy/coercion. This file calls nothing resident in the
; main ROM: every callee is in this assembly unit (tools/check_tenant_closure.py
; checks that no basic/*.asm symbol is referenced here).
;
; --- RAM: the param block is the only RAM this file touches ------------------
; Besides it: PRGEND is read only, and ARYTAB is read and written (the
; one live pointer the scalar insert-and-shift maintains). The block is
; basic/sysvars.inc's ARY_OP..ARY_ERR span ($F6EA-$F6F9), aliased onto
; tokeniser/CLOAD/store_line scratch that is dead whenever an array reference
; can execute. It has no slack, and CURLINE sits immediately above it, so this
; file cannot claim another RAM byte. ary_alloc/ary_resolve's transient
; bookkeeping therefore lives on the hardware stack, addressed through IY as a
; per-call frame pointer (DEC SP/INC SP touch no register or flag other than
; SP, so reserving and releasing the frame is safe on every call/return path;
; IY is otherwise unused by this file).


; --- ary_engine: the tenant entry point (SUBROM_IDX_ARY) ---------------------
; Reads ARY_OP and dispatches:
;   0 RESOLVE   element address for read/write; auto-dimensions an undeclared
;               array to bound 10 on first touch (docs/keywords/DIM.md)
;   1 DIM       explicit declaration, redim-checked
;   2 ERASE     free an existing array, reverting it to undeclared
;   3 COPY_STR  STRMAX-clamped copy from (STRPTR) into (ARY_ADDR), for the
;               string array store path only; ignores ARY_KEY/TYPE/NIDX/IDX
;               (the caller resolved the destination with a prior op 0 and
;               passes it as ARY_ADDR)
;   4 SCALAR_FIND, 5 SCALAR_ALLOC   scalar-variable region ops (below)
; Writes ARY_ADDR (RESOLVE only, harmless on DIM/ERASE/COPY_STR) and ARY_ERR:
; 0 ok; 1 Subscript out of range; 2 Illegal function call/negative/not found;
; 3 Redimensioned; 4 Out of memory (an allocation that will not fit variable
; space); 5 Out of string space (a string body that will not fit the `CLEAR n`
; pool; see acs_oom). Clobbers everything (tenant convention; the caller is
; under subrom_call/CALSLT, which already clobbers all registers).
ary_engine:
                ld      a,(ARY_OP)
                or      a
                jr      z,aeng_resolve
                cp      1
                jr      z,aeng_dim
                cp      2
                jr      z,aeng_erase
                cp      3
                jr      z,aeng_copy_str
                cp      4
                jp      z,aeng_scalar_find  ; slice4b-scalar-reloc.md §4, Q4
                jp      aeng_scalar_alloc   ; op==5: the only other value the
                                            ; main-ROM glue writes
aeng_resolve:
                ld      bc,(ARY_KEY)
                ld      a,(ARY_TYPE)
                call    ary_resolve         ; -> HL=elem addr, A=err (0 ok)
                ld      (ARY_ADDR),hl
                jr      aeng_dim_err        ; ARY_ERR := A (shared tail)

; --- aeng_dim: ARY_OP=1 (explicit DIM). BC/A come from ARY_KEY/ARY_TYPE;
; (ARY_NIDX)/(ARY_IDXP) locate the caller-parsed bound list. ary_find
; first: if the array already exists (an earlier DIM or an auto-dim touched
; it) -> ARY_ERR=3 (Redimensioned array); else ary_alloc with the
; parsed bounds.
aeng_dim:
                ; Negative-bound check, as ary_resolve's aryr_neg does per
                ; subscript: DIM A(-1) is Illegal function call. Without it
                ; bound=-1 ($FFFF) reaches ary_count_elems as bound+1 = 0 and
                ; silently allocates an empty array. It runs before the ARY_KEY
                ; load because it counts in B; between ary_find and ary_alloc
                ; it would clobber the key's name0.
                ld      a,(ARY_NIDX)
                ld      b,a
                ld      ix,(ARY_IDXP)       ; the bound list is the caller's
                                            ; on-stack block, addressed at its HIGH
                                            ; end (bound 0) and walked DOWNWARD
                ; (B = ndim, >=1: the parser aborts an empty list before the call)
aeng_dim_neglp:
                ld      a,(ix+1)            ; bound_k high byte
                and     $80
                jr      nz,aeng_dim_neg
                dec     ix
                dec     ix
                djnz    aeng_dim_neglp
                ld      bc,(ARY_KEY)
                ld      a,(ARY_TYPE)
                call    ary_find            ; BC,A -> CF/HL. BC is preserved, A is
                                            ; not (af_notfound's `or a` leaves 0),
                                            ; so TYPE is re-read below
                jr      c,aeng_dim_redim
                ld      a,d                 ; TYPE back: ary_find leaves D = the
                                            ; target type on both exits
                ld      ix,(ARY_IDXP)       ; bounds source = the caller-parsed list
                call    ary_alloc           ; BC,A,IX -> HL=new desc+CF; else A=err(4)
                jr      nc,aeng_dim_err     ; A already holds the OOM err code (4)
                ; Shared exits: every op ends here or at asf_found.
aeng_ok:
                xor     a                   ; ok
                jr      aeng_dim_err
aeng_dim_redim:
                ld      a,3                 ; Redimensioned array
                jr      aeng_dim_err
aeng_dim_neg:                               ; (also ERASE's not-found exit)
                ld      a,2                 ; Illegal function call (negative bound)
aeng_dim_err:
                ld      (ARY_ERR),a
                ret

; --- aeng_erase: ARY_OP=2 (ERASE, docs/spec-basic-arrays-slice2-erase.md §4.2).
; Evidence: docs/spec-basic-lrvar.md §5.4 (CF-3300: the reference keeps a field alive across
; ERASE of a sibling).
; BC/A come from ARY_KEY/ARY_TYPE (set by main-ROM ex_erase). ary_find first:
; not found (never dimmed, already erased, or a type mismatch -- type is part
; of the key; docs/concepts/variables.md) -> ARY_ERR=2 (Illegal function call); found -> compact
; the descriptor list by sliding every following descriptor (plus the
; terminator) down over the erased one, freeing exactly its own stride.
aeng_erase:
                ld      bc,(ARY_KEY)
                ld      a,(ARY_TYPE)
                call    ary_find            ; CF set+HL=desc base if found; CF
                                            ; clear if not (BC preserved)
                jr      nc,aeng_dim_neg     ; not found -> ARY_ERR=2 (IFC)
                ; Found: HL = desc (= DST, the compaction target). src =
                ; desc+stride; count = ARYTOP-src, where ARYTOP is the byte
                ; past the $0000 terminator, found by a stride-walk starting AT
                ; src (nothing before src changes, so no re-walk from ARYBASE).
                ; The terminator is the sentinel and the LDIR below moves it
                ; with the following descriptors, so that is the whole fix-up.
                ; Erasing the last (or only) array: src lands on the terminator,
                ; the walk ends at once (count=2) and the LDIR slides the
                ; terminator onto desc, which is ARYBASE when desc was the only
                ; array -- the "no arrays" state ary_reset writes.
                push    hl                  ; [DST] (= desc)
                call    ary_stride          ; HL(preserved=desc) -> DE=stride
                add     hl,de               ; HL = SRC = desc+stride
                push    hl                  ; [SRC]
aer_walk:
                ld      a,(hl)              ; name0 (0 = terminator)
                or      a
                jr      z,aer_top
                call    ary_stride          ; HL(preserved) -> DE=stride
                add     hl,de
                jr      aer_walk
aer_top:
                inc     hl
                inc     hl                  ; HL = ARYTOP (byte past the terminator)
                pop     de                  ; DE = SRC restored
                or      a
                sbc     hl,de               ; HL = ARYTOP - SRC = COUNT
                ld      b,h
                ld      c,l                 ; BC = COUNT
                ex      de,hl               ; HL = SRC (was DE); DE = COUNT
                                            ; (dead -- already latched in BC)
                pop     de                  ; DE = DST (desc) restored
                ; A FIELDed element's descriptor is the element slot itself, so
                ; the LDIR carries it down with the rest and nothing needs re-aiming.
                ei                          ; the array region moves with interrupts
                                            ; on, as scv_alloc's LDDR does
                ldir                        ; slide [SRC..SRC+COUNT) down onto
                                            ; DST: every following descriptor and
                                            ; the terminator. Safe: dst < src, the
                                            ; ascending shift-left idiom
                di
                jr      aeng_ok             ; ARY_ERR=0 ok. (Not found went to
                                            ; aeng_dim_neg: 2 -> IFC, ary_errmap ->
                                            ; FPERR=8.)

; --- aeng_copy_str: ARY_OP=3 (COPY_STR, docs/spec-basic-arrays-slice3-strings.md §5.1/§5.2;
; docs/spec-basic-arrays-slice4a-string-heap.md §10 "String array element load/store").
; dest = (ARY_ADDR), an element
; address the caller already resolved with a prior op=0 call (a 3-byte
; [len][ptr] slot); source = (STRPTR), a plain RAM sysvar (RAM pages 2/3 are
; always mapped to a page-0 tenant). Store = heap_alloc(len) + copy + write the
; [len][ptr] descriptor: value semantics, a fresh body per store with no
; aliasing, as str_set_key does (vars.asm). heap_alloc/str_body_copy are
; co-resident in this page-0 image, so these are in-page calls.
;
; heap_alloc may fail: ARY_ERR=5 then (its own code; ary_errmap maps 5 ->
; FPERR_STROOM -> ERR 14 "Out of string space", which is what both references
; answer).
; GC safety (§5.2(4)): heap_alloc(len) may itself trigger a GC, so the source
; descriptor is re-read via STRPTR (a stable sysvar address, never a bare body
; pointer) only after heap_alloc returns. A mid-alloc relocation of the
; source's own body (if it is heap-resident) is picked up by str_body_copy's
; re-read contract. Clobbers A,B,C,D,E,H,L.
aeng_copy_str:
                ei                          ; heap_alloc can run a whole GC, and
                                            ; under DI that lost VBLANKs (107 ms
                                            ; gaps, a typed RETURN dropped).
                                            ; Page-0 tenant: the $0038 trampoline
                                            ; serves the IRQ (strheap_engine has the
                                            ; full argument); this op's SP frames sit
                                            ; below SP. Here and not at ary_engine:
                                            ; scalar lookups (ops 4/5) share the entry
                                            ; and are the hottest path in BASIC; with
                                            ; CLEARPOOL no other op reaches a GC.
                                            ; DI before ret (the trampoline contract,
                                            ; spec-basic-subrom-trampoline.md §2.2).
                call    acs_body
                di
                ret
acs_body:
    IF CLEARPOOL
                ; A temp source is adopted, as sh_var_store does: the scalar
                ; store (str_set_key -> op 12) and this element store are the
                ; same operation on two destinations and must charge the pool
                ; alike (`CLEAR 500 : DIM A$(2) : A$(1)=STRING$(100,"A")` reads
                ; 400 on the reference). A temp uniquely owns its body and is
                ; discarded at the statement boundary, so take the body and zero
                ; the temp's descriptor (one body, one GC root). A non-temp
                ; source still copies below.
                ld      hl,(STRPTR)
                call    sh_hl_is_temp       ; HL preserved
                jr      nc,acs_copy
                ld      de,(ARY_ADDR)       ; DE = dest element slot
                ld      bc,3
                ldir                        ; dest := [len][ptr] verbatim
                ld      hl,(STRPTR)
                ld      (hl),0              ; temp.len = 0
                inc     hl
                ld      (hl),0
                inc     hl
                ld      (hl),0              ; temp.ptr = 0 -> no longer a GC root
                jr      acs_ok              ; ARY_ERR=0 ok
acs_copy:
    ENDIF
                ld      hl,(STRPTR)         ; HL = source descriptor (stable address)
                ld      a,(hl)              ; source length (already 0..255 --
                                            ; STRMAX=255 is the length field's own
                                            ; max, no clamp arithmetic needed)
                call    heap_alloc          ; A=len -> CF+HL=new body ptr / CF clear=OOM
                jr      nc,acs_oom
                push    hl                  ; guard the new (fresh, unaliased) body ptr
                ld      hl,(STRPTR)         ; HL = source descriptor (stable; re-fetch --
                                            ; str_body_copy re-reads len+ptr fresh from
                                            ; here, §5.2(4) GC-safety)
                pop     de                  ; DE = new body ptr
                push    de                  ; re-guard it for the descriptor write below
                call    str_body_copy       ; HL(source desc), DE(dest body) -> copies
                                            ; the source's CURRENT length bytes
                ld      hl,(STRPTR)
                ld      a,(hl)              ; length (re-read once more; unchanged --
                                            ; nothing mutates the source mid-op)
                ld      hl,(ARY_ADDR)       ; HL = dest element slot
                ld      (hl),a              ; dest.len
                inc     hl
                pop     de                  ; DE = body ptr (guarded above)
                ld      (hl),e
                inc     hl
                ld      (hl),d              ; dest.ptr := the new heap body
acs_ok:
                xor     a                   ; 0 ok
                jr      acs_set
acs_oom:
                ld      a,5                 ; ARY_ERR 5 = out of string space, its
                                            ; own code. 4 is the allocation
                                            ; failure (ary_errmap: 4 -> ERR 7 `Out
                                            ; of memory`); a store that cannot get
                                            ; a body answers `Out of string space`
                                            ; (ERR 14) on both references
                                            ; (docs/aryoos-msx1-characterization.md:
                                            ; `CLEAR 60:DIM A$(5):B$=STRING$(25,"A")
                                            ; :A$(1)=B$:A$(2)=B$`). So the code
                                            ; splits allocation vs body, not numeric
                                            ; vs string: `DIM A$(20000)` is a string
                                            ; array whose slots do not fit variable
                                            ; space and is `Out of memory` on all
                                            ; three machines, so ary_alloc's OOM
                                            ; (aal_oom, scv_oom) stays 4.
acs_set:
                ld      (ARY_ERR),a
                ret

; =============================================================================
; Numeric scalar region (docs/spec-basic-arrays-slice4b-scalar-reloc.md): ARY_OP
; codes 4 (SCALAR_FIND) / 5 (SCALAR_ALLOC), reusing ARY_KEY/ARY_TYPE/ARY_ADDR/
; ARY_ERR as RESOLVE does. Scalars live in the same contiguous region as
; arrays: [PRGEND+2, ARYTAB) is the scalar region, [ARYTAB, ARYEND) the array
; region, sharing one FRETOP collision check (§2/§4). Entry format:
; [name0][name1][type][value:elsize], stride = elsize+3, key (name0,name1,type).
; =============================================================================

; --- aeng_scalar_find: ARY_OP=4 (find only, no insert -- reading an unset
; scalar must not create it). Writes ARY_ADDR = the entry address, or 0 if not
; found (0 is never a valid entry address -- program text starts at $8001);
; ARY_ERR always 0 (a miss is not an error: unset scalars read as 0).
aeng_scalar_find:
                ld      bc,(ARY_KEY)
                ld      a,(ARY_TYPE)
                call    scv_find            ; BC,A -> CF/HL
                jr      c,asf_found
                ld      hl,0                ; not found -> ARY_ADDR=0
asf_found:
                ld      (ARY_ADDR),hl
                xor     a                   ; find never errors
asa_err:                                    ; (SCALAR_ALLOC's error exit: A = 4)
                ld      (ARY_ERR),a
                ret

; --- aeng_scalar_alloc: ARY_OP=5 (find-or-insert, §3a). Writes ARY_ADDR = the
; entry address (found or freshly inserted) and ARY_ERR (0 ok / 4 Out of
; memory, the same code and ary_errmap mapping as an array allocation, §7.3).
aeng_scalar_alloc:
                ld      bc,(ARY_KEY)
                ld      a,(ARY_TYPE)
                call    scv_alloc           ; BC,A -> CF+HL=addr / CF clear+A=err(4)
                jr      c,asf_found         ; ARY_ADDR=HL, ARY_ERR=0 -- find's own tail
                jr      asa_err             ; A already = 4 (OOM)

; --- fn_shadow_find: shadow lookup for the formals of an FN call in progress.
; in: BC = key (name0,name1), A = type. out: CF set -> HL = the shadow slot,
; shaped like a scalar entry ([name0][name1][type][value]) so callers are
; unchanged; CF clear -> not a formal, walk the real chain. Preserves BC and A;
; clobbers D, E, H, L -- scv_find's own contract.
;
; It lives in the tenant so the main ROM pays nothing: scv_find reaches all
; four accessors at once (var_find_typed, var_alloc_or_find via ARY_OP 4/5, and
; str_get_key/str_set_key, since string scalars share the chain at type=1),
; where a `call fn_shadow` prelude in each of the four (basic/vars.asm) would
; cost main-ROM bytes. The CALSLT it rides on is one every scalar reference
; already pays.
;
; The fast path "no FN call in progress" is the first test. FN_FEND holds the
; LOW BYTE of one-past the live frame and equals low FN_PAREA when no call is
; running; the area never crosses a page (sysvars.inc asserts it), so one byte
; is the whole bound. A stale frame would be a silent wrong answer: `X` would
; keep reading a dead formal after the call. raise_error resets FN_FEND for that
; reason (basic/interp.asm); rows o.errfend18 / o.errfend13 (`X` = 5 after a
; body whose fault reached raise_error with the frame still live) cover it. (`X/0`
; is a deferred error realized at the statement boundary, so its FN call
; returns normally and fn_leave restores the frame first; it does not test the
; reset.)
fn_shadow_find:
                ld      d,a                 ; D = the type being looked up
                ld      hl,FN_PAREA
fsf_lp:
                ld      a,(FN_FEND)
                cp      l
                jr      z,fsf_miss          ; walked the whole live frame
                ld      a,(hl)              ; name0
                inc     hl
                sub     b
                ld      e,a
                ld      a,(hl)              ; name1
                inc     hl
                sub     c
                or      e
                ld      e,a
                ld      a,(hl)              ; type -- A%/A!/A#/A$/A are five
                inc     hl                  ; distinct formals, as they are five
                sub     d                   ; distinct scalars
                or      e
                jr      z,fsf_hit
                ld      a,FN_SLOTSZ-3       ; HL is at slot+3; step to the next slot
                add     a,l
                ld      l,a
                jr      fsf_lp
fsf_hit:
                dec     hl
                dec     hl
                dec     hl                  ; HL = the slot BASE (an entry address)
                ld      a,d
                scf
                ret
fsf_miss:
                ld      a,d
                or      a                   ; CF clear
                ret

; --- scv_find: BC=key(name0,name1), A=type -> CF set+HL=entry base if found;
; CF clear+HL=(ARYTAB) if not found (the insertion point: the walk never
; overshoots the region end). Preserves BC, so the caller keeps the key for
; scv_alloc's insert. Type is part of the key (A/A%/A! are distinct scalars,
; as for arrays). The scalar region has no terminator (it is bounded
; by the stored ARYTAB), so the loop test is "reached ARYTAB", not "name0
; is 0" (a scalar's name0 is never 0; entries are never deleted). Clobbers
; A,D,E,H,L.
scv_find:
                call    fn_shadow_find      ; a formal of the FN call in
                ret     c                   ; progress SHADOWS the variable
                ld      d,a                 ; D = target type
                ld      hl,(PRGEND)
                inc     hl
                inc     hl                  ; HL = scalar-region base
scvf_lp:
                ; The end test is byte-wise against (ARYTAB), not `ld de,
                ; (ARYTAB)` plus a 16-bit subtract: D holds the target type for
                ; the rest of the walk and must not be clobbered.
                ld      a,(ARYTAB+1)        ; ARYTAB high byte
                cp      h
                jr      nz,scvf_go
                ld      a,(ARYTAB)          ; ARYTAB low byte
                cp      l
                jr      z,scvf_notfound     ; HL == ARYTAB -> reached the end
scvf_go:
                ld      a,(hl)              ; name0
                cp      b
                jr      nz,scvf_skip
                push    hl
                inc     hl
                ld      a,(hl)              ; name1
                inc     hl
                ld      e,(hl)              ; type
                pop     hl
                cp      c
                jr      nz,scvf_skip
                ld      a,e
                cp      d
                jr      nz,scvf_skip
                scf
                ret
scvf_skip:
                ; Advance by this entry's stride: 3 header bytes +
                ; elsize_from_type(type), the same map ary_stride/ary_alloc
                ; use (a string entry strides 6, not 4). elsize_from_type
                ; clobbers A only, so D keeps the caller's target type.
                push    hl
                inc     hl
                inc     hl
                ld      a,(hl)              ; type byte (stride source)
                pop     hl
                call    elsize_from_type    ; A = elsize (identity for 2/4/8;
                                            ; 3 for type=1 string)
                add     a,3                 ; A = total entry width
                add     a,l
                ld      l,a
                jr      nc,scvf_lp
                inc     h
                jr      scvf_lp
scvf_notfound:
                or      a                   ; CF clear; HL = ARYTAB
                ret

; --- scv_alloc: BC=key, A=type -> CF set+HL=entry base (found or newly -------
; inserted) / CF clear+A=4 (Out of memory: nothing moved or written, so state
; stays consistent, §7.3). Not found -> insert-and-shift (§3a): open a
; `stride`-byte hole at the current ARYTAB by shifting the entire array region
; [ARYTAB, ARYEND+2) up by `stride`, collision-checked before anything moves.
; String-array element descriptors move with their array block; their heap
; `ptr` values are untouched.
; Scratch frame on the stack, IY-addressed, 19 bytes (the convention of
; ary_alloc and sub/strheap.asm; no fixed RAM byte is spare here either):
;   +0 KEY_C(name1) +1 KEY_B(name0) +2 TYPE +3 STRIDE +4/5 OLDBASE(=old
;   ARYTAB) +6/7 OLDEND(=old array terminator addr) +8/9 NEWEND(=OLDEND+
;   STRIDE) +10/11 CEND(=NEWEND+2) +12 RETRIED +13..+18 unused (the block
;   bounds live in registers; the frame keeps its size so the SP-derived
;   edges sp_ceil and the variable-region limits are measured against stay put)
; Clobbers A,B,C,D,E,H,L,IX,IY.
scv_alloc:
                call    scv_find            ; BC,A -> CF/HL; BC preserved
                ret     c                   ; already exists -> done
                ; Not found: HL = ARYTAB (= old scalar-region end = the
                ; insertion point). Open the frame; HL (scv_find's result) is
                ; carried through DE, which is dead here (its first use below
                ; is a write), and so are the flags (IY is set next).
                ex      de,hl
                ld      hl,-19
                add     hl,sp
                ld      sp,hl               ; reserve a 19-byte scratch frame
                ex      de,hl
                ld      iy,0
                add     iy,sp               ; IY = frame base
                ld      (iy+4),l
                ld      (iy+5),h            ; OLDBASE = HL (from scv_find)
                ld      (iy+0),c            ; KEY name1
                ld      (iy+1),b            ; KEY name0
                ld      a,(ARY_TYPE)        ; reload (scv_find clobbers A, as
                                            ; ary_find does in aeng_dim)
                ld      (iy+2),a            ; TYPE
                ; STRIDE = elsize_from_type(type)+3, the same map scv_find/
                ; ary_stride/ary_alloc use (a string scalar strides 6).
                ; Clobbers A only -- IY/the frame survive.
                call    elsize_from_type
                add     a,3
                ld      (iy+3),a            ; STRIDE
                call    strheap_aryend      ; HL = OLDEND (current array-
                                            ; region terminator address; the
                                            ; same in-page call ary_alloc's
                                            ; GC-retry makes)
                ld      (iy+6),l
                ld      (iy+7),h            ; OLDEND
                ld      e,(iy+3)
                ld      d,0
                add     hl,de               ; HL = NEWEND = OLDEND + STRIDE
                jp      c,scv_oom           ; defensive wrap guard (mirrors
                                            ; ary_alloc's own $FFFE/$FFFF one)
                ld      (iy+8),l
                ld      (iy+9),h            ; NEWEND
                ld      de,2
                add     hl,de               ; HL = CEND = NEWEND+2 (address
                                            ; just past the shifted terminator)
                jp      c,scv_oom
                ld      (iy+10),l
                ld      (iy+11),h           ; CEND
                xor     a
                ld      (iy+12),a           ; RETRIED = 0
scv_ceil_try:
    IF CLEARPOOL
                ; The ceiling is the string-pool floor, not FRETOP: the
                ; variable/array region grows up to where `CLEAR n` put the
                ; boundary. Failure stays ERR 7 (`Out of memory`): variable
                ; space ran out, not string space.
                ; There is no GC retry here: GC compacts string bodies upward
                ; and never moves the boundary, so a retry would repeat the
                ; same comparison. (iy+12), RETRIED, stays allocated but
                ; unused so every later frame offset stays absolute.
                ; strheap_varceil, not strheap_floor: the file-channel table is
                ; carved between them, and an array that grew into it would be
                ; overwritten by the next channel switch. Same clobber set;
                ; touches neither IX nor IY.
                call    strheap_varceil     ; HL = the variable-region ceiling
                ; Reserve the machine stack under it: SP lives below `CSP` and
                ; strheap_varceil clamps to `CSP` itself, so without this the
                ; array region would grow straight through the live stack. The
                ; subtraction cannot wrap: the ceiling is a RAM address >= $8000,
                ; and a zero CSP leaves the clamp standing down.
                ; STK_EDGE_RESERVE is defined in basic/sysvars.inc. DE is loaded
                ; next.
                ld      de,-STK_EDGE_RESERVE
                add     hl,de               ; keep STK_EDGE_RESERVE below the ceiling
                call    sp_ceil             ; and below the LIVE SP
    ELSE
                ld      hl,(FRETOP)         ; ceiling
    ENDIF
                ld      e,(iy+10)
                ld      d,(iy+11)           ; DE = CEND
                ex      de,hl               ; HL = CEND, DE = ceiling
                or      a
                sbc     hl,de               ; HL = CEND - ceiling
                jr      c,scv_ceil_fits     ; CEND < ceiling -> fits
    IF CLEARPOOL
                jr      scv_oom
    ELSE
                ld      a,(iy+12)
                or      a
                jp      nz,scv_oom          ; already retried once -> genuine OOM
                ld      a,1
                ld      (iy+12),a
                call    strheap_gc          ; recompute FRETOP (GC never
                                            ; touches array/scalar data --
                                            ; PRESERVES IY, so our frame
                                            ; survives, exactly like
                                            ; ary_alloc's own retry)
                jr      scv_ceil_try
    ENDIF
scv_ceil_fits:
                ; SRC_LAST = OLDEND+1 ; DST_LAST = SRC_LAST+STRIDE ;
                ; COUNT = SRC_LAST-OLDBASE+1  (the block to shift is
                ; [OLDBASE, OLDEND+2), i.e. SRC_LAST is its last byte).
                ; Computed in registers; the frame's +13..+18 slots are unused.
                ld      l,(iy+6)
                ld      h,(iy+7)            ; HL = OLDEND
                inc     hl                  ; HL = SRC_LAST
                ld      c,(iy+4)
                ld      b,(iy+5)            ; BC = OLDBASE
                push    hl
                or      a
                sbc     hl,bc               ; HL = SRC_LAST - OLDBASE
                inc     hl                  ; HL = COUNT
                ld      b,h
                ld      c,l                 ; BC = COUNT
                pop     hl                  ; HL = SRC_LAST
                ld      e,(iy+3)
                ld      d,0                 ; DE = STRIDE
                ex      de,hl
                add     hl,de
                ex      de,hl               ; DE = DST_LAST = SRC_LAST+STRIDE
                ; --- LDDR: (DE=DST_LAST) <- (HL=SRC_LAST), BC=COUNT --------
                ; Descending, because the destination is above the source
                ; throughout (dst = src + STRIDE): no byte is written before it
                ; is read (the direction sg_move_one's LDDR uses).
                ; The move is the whole array region (1.7 KB took ~10 ms) and
                ; the VG-8020 makes it with interrupts on. A page-0 tenant may
                ; run EI (the $0038 trampoline); the ISR touches nothing in
                ; [OLDBASE, DST_LAST], which stays below the live SP (sp_ceil
                ; above).
                ei
                lddr
                di
                ; --- write the new scalar entry at OLDBASE (the freed hole) -
                inc     hl                  ; HL = OLDBASE = new entry addr (LDDR
                                            ; left SRC_LAST-COUNT = OLDBASE-1)
                ld      a,(iy+1)            ; name0
                ld      (hl),a
                inc     hl
                ld      a,(iy+0)            ; name1
                ld      (hl),a
                inc     hl
                ld      a,(iy+2)            ; type
                ld      (hl),a
                inc     hl                  ; HL -> value field
                ; B = elsize_from_type(type), not the raw type byte: a string
                ; scalar's value field is the 3-byte [len][ptr] descriptor.
                ; Clobbers A only, so HL (the write cursor) survives.
                call    elsize_from_type
                ld      b,a                 ; B = value width (elsize); zeroed by
                                            ; a local loop because this tenant
                                            ; cannot call main-ROM zero_fill (as
                                            ; ary_alloc's aal_zero_lp)
scva_zero_lp:
                ld      (hl),0
                inc     hl
                djnz    scva_zero_lp
                ; --- ARYTAB += STRIDE (the scalar region has grown) --------
                ld      hl,(ARYTAB)
                ld      e,(iy+3)
                ld      d,0
                add     hl,de
                ld      (ARYTAB),hl
                ; --- return HL = new entry base, CF set ---------------------
                ld      e,(iy+4)
                ld      d,(iy+5)            ; the caller's result HL is carried
                ld      hl,19               ; in DE (dead here; the `scf` below
                add     hl,sp               ; sets the flag it returns)
                ld      sp,hl               ; deallocate the 19-byte frame
                ex      de,hl
                ; The region's end just moved: refresh the control pool's
                ; collision floor. HL is the caller's result, so it rides the
                ; stack across the walk.
                push    hl
                call    strheap_ctllim
                pop     hl
                scf
                ret
scv_oom:
                ld      hl,19               ; HL is no result on this path (A=4,
                add     hl,sp               ; CF clear below), so deallocate the
                ld      sp,hl               ; 19-byte frame
                ld      a,4                 ; ARY_ERR: Out of memory (same
                                            ; code arrays' own OOM uses)
                or      a                   ; CF clear
                ret
; --- ARY_AUTODIM_BOUNDS: four words, each 10 ---
; Read-only data. ary_resolve's auto-dim path points IX at the last word
; (aeng_dim points IX at the caller's on-stack block instead); both feed the
; same ary_alloc. Four words suffice: auto-dim past four subscripts can never
; allocate (11^5 elements is 322102 B even at 2 B each), so ary_resolve answers
; `Subscript out of range` first (aryr_autodim_soor). All entries are equal, so
; the downward walk may start at any word with ndim words below it.
ARY_AUTODIM_BOUNDS:
                dw      10,10,10,10

; --- ary_mul16_checked: HL,DE (unsigned 16-bit) -> DE = HL*DE truncated ----
; to 16 bits; CF set = the true 32-bit product does not fit 16 bits (DE is
; then only the low 16 bits). Self-contained MSB-first shift-add multiply;
; this tenant calls nothing resident in the main ROM.
; IX is borrowed for the remaining multiplier (shifted with `add ix,ix`, which
; sets CF from bit 15 like ADD HL,HL) and is pushed/popped, so the caller's IX
; (e.g. ary_resolve's subscript-block pointer) survives.
; Every caller passes a small multiplier in DE, so leading 0 bits of the
; multiplier are skipped without shifting the accumulator: a zero high byte
; skips eight at once, then single bits until the first 1, which loads the
; accumulator with the multiplicand outright. HL = 1 returns DE unchanged.
; Clobbers A,B,C,H,L (+DE, the output).
; Evidence: scratchpad/trapcost_prof.out.
ary_mul16_checked:
                ld      a,h
                or      a
                jr      nz,amc_go
                ld      a,l
                cp      1
                ret     z                   ; HL = 1: DE*1; `cp 1` on 1 leaves CF clear
amc_go:
                push    ix                  ; save the caller's IX
                ld      b,h
                ld      c,l                 ; BC = multiplicand (operand 1, HL)
                ld      a,d
                or      a
                ld      a,16
                jr      nz,amc_set
                ld      d,e
                ld      e,0                 ; multiplier <<= 8: eight 0 bits gone
                ld      a,8
amc_set:
                push    de
                pop     ix                  ; IX = multiplier (DE), consumed by the shifts below
                ld      hl,0
                ld      d,h
                ld      e,l                 ; DE:HL = 0 (32-bit acc; DE=hi, HL=lo)
amc_skip:
                add     ix,ix               ; leading bit out
                jr      c,amc_first
                dec     a
                jr      nz,amc_skip
                jr      amc_done            ; multiplier 0: the product is 0
amc_first:
                ld      h,b
                ld      l,c                 ; acc = multiplicand (0 << 1 + BC)
                dec     a
                jr      z,amc_done
amc_lp:
                add     hl,hl               ; acc <<= 1
                rl      e
                rl      d
                add     ix,ix               ; shift the multiplier left; CF = bit shifted out (MSB-first)
                jr      nc,amc_next         ; bit=0: no add
                add     hl,bc               ; acc_lo += multiplicand
                jr      nc,amc_next
                inc     de                  ; propagate the carry into acc_hi
amc_next:
                dec     a
                jr      nz,amc_lp
amc_done:
                ; DE:HL = the true 32-bit product (DE=high, HL=low)
                ld      a,d
                or      e                   ; A = 0 iff the high word is 0; `or` also clears CF
                ex      de,hl               ; DE = low16 (the result either way); EX keeps the flags
                pop     ix                  ; caller's IX restored (POP: no flag effect)
                ret     z                   ; no overflow: CF already clear
                scf
                ret

; --- ary_count_elems: HL=bounds ptr (LE words), B=ndim(>=1) -> DE=count ----
; (Pi(bound_k+1)). CF set = overflow (DE not meaningful; early return).
; HL addresses bound 0 at the HIGH end of the list and the walk runs downward
; (see the file header); the product is order-independent. HL is not returned
; advanced: the only caller (ary_alloc) never reads the cursor back.
; Clobbers A,B,C,D,E,H,L.
ary_count_elems:
                ld      de,1
ace_lp:
                ld      a,b
                or      a
                ret     z                   ; done: DE=count, CF clear
                dec     b
                push    bc                  ; [ndim_remaining(B), junk(C)]
                push    hl                  ; [old bounds cursor]
                ld      c,(hl)
                inc     hl
                ld      b,(hl)              ; BC=bound_k(raw); HL=&bound_k high byte
                dec     hl
                dec     hl
                dec     hl                  ; HL=&bound_{k+1} (downward)
                inc     bc                  ; BC=bound_k+1
                ex      (sp),hl             ; TOS<-advanced cursor; HL<-old (discard)
                ex      de,hl               ; HL=running count; DE=old cursor (discard)
                push    bc
                pop     de                  ; DE=bound_k+1
                call    ary_mul16_checked   ; HL(count)*DE(bound_k+1)->DE=count,CF=ovf
                pop     hl                  ; advanced cursor restored
                pop     bc                  ; ndim_remaining restored (POP: no flags)
                jr      nc,ace_lp
                ret                         ; CF set: overflow (stack balanced)

; --- elsize_from_type: A=type (1/2/4/8) -> A=elsize (bytes per element) ----
; (docs/spec-basic-arrays-slice3-strings.md §4/§5.1; docs/spec-basic-arrays-slice4a-string-heap.md §3)
; Numeric elements are `type` bytes. A string element (type 1) is a 3-byte
; [len:1][ptr:2] descriptor pointing at a body in the string heap (the shape of
; a `$` variable's STRTAB tail), independent of STRMAX; len=0/ptr=0 is the
; empty string, so the zero-fill in ary_alloc yields empty strings. Used
; wherever a byte count is needed (ary_alloc's data sizing, ary_resolve's
; ELSIZE); the descriptor's own stored type byte stays the raw 1/2/4/8.
; Preserves BC,D,E,H,L. Clobbers A only.
elsize_from_type:
                cp      1
                ret     nz                  ; numeric (2/4/8): elsize = type
                ld      a,3                 ; string (type=1): the [len:1][ptr:2] heap descriptor
                ret

; --- ary_stride: HL=descriptor base (name0) -> DE=total byte size ----------
; (6+2*ndim+elsize*count), read from the cached stride field. HL preserved;
; clobbers only DE.
ary_stride:
                push    hl
                inc     hl
                inc     hl
                inc     hl
                inc     hl                  ; HL -> stride field (+4)
                ld      e,(hl)
                inc     hl
                ld      d,(hl)              ; DE = cached stride
                pop     hl                  ; HL restored
                ret

; --- ary_find: BC=key(name0,name1), A=type -> CF set+HL=descriptor base if -
; found; CF clear+HL=terminator/tail slot if not found. Preserves BC. Type is
; part of the key (A/A%/A! are distinct arrays). Clobbers A,D,E,H,L; D = the
; target type on BOTH exits, which aeng_dim and ary_resolve rely on: keep it
; if this walk changes.
ary_find:
                ld      d,a                 ; D = target type
                ld      hl,(ARYTAB)         ; HL = ARYBASE (the stored scalar-region-end cell)
af_lp:
                ld      a,(hl)              ; name0 (0 = terminator)
                or      a
                jr      z,af_notfound
                cp      b
                jr      nz,af_skip
                push    hl
                inc     hl
                ld      a,(hl)              ; name1
                inc     hl
                ld      e,(hl)              ; type
                pop     hl
                cp      c
                jr      nz,af_skip
                ld      a,e
                cp      d
                jr      nz,af_skip
                scf
                ret
af_skip:
                push    de                  ; guard target type; ary_stride keeps BC
                call    ary_stride          ; HL(preserved) -> DE=stride
                add     hl,de               ; HL = next descriptor candidate
                pop     de                  ; target type restored
                jr      af_lp
af_notfound:
                or      a                   ; CF clear
                ret

; --- ary_alloc: BC=key, A=type, IX=bounds source (ndim int16 LE words; ------
; (ARY_NIDX)=ndim) -> appends a new descriptor at the tail (found by a fresh
; terminator walk from ARYBASE): [name0][name1][type][ndim][stride][bounds...]
; [zero-filled data], then a fresh 2-byte $0000 terminator. Out: HL=new
; descriptor base, CF set. On failure CF clear, nothing written, A = ARY_ERR:
; 1 `Subscript out of range` when the element data would not fit a 16-bit byte
; count (aal_soor), 4 `Out of memory` when descriptor+terminator would cross
; the ceiling or wrap the address space.
; Scratch frame on the stack, IY-addressed, 10 bytes: KEY(2)/TYPE(1)/TAIL(2)/
; DATA_BYTES(2)/CEND(2)/RETRIED(1). The ceiling is FRETOP (the string heap's
; low boundary); on a collision the heap is GC'd once and the check retried
; (CLEARPOOL builds use the pool ceiling instead, with no retry). Evidence:
; docs/spec-basic-arrays-slice4a-string-heap.md §2/§5.4.
; Clobbers A,B,C,D,E,H,L,IX,IY.
ary_alloc:
                ld      hl,-10              ; HL and flags are dead here
                add     hl,sp
                ld      sp,hl               ; reserve a 10-byte scratch frame
                ld      iy,0
                add     iy,sp               ; IY = frame base
                ld      (iy+0),c            ; KEY name1 (C)
                ld      (iy+1),b            ; KEY name0 (B)
                ld      (iy+2),a            ; TYPE
                ld      hl,(ARYTAB)         ; HL = ARYBASE
aal_walk:
                ld      a,(hl)
                or      a
                jr      z,aal_tail
                call    ary_stride          ; HL(preserved) -> DE=stride
                add     hl,de
                jr      aal_walk
aal_tail:
                ld      (iy+3),l
                ld      (iy+4),h            ; TAIL
                ld      a,(ARY_NIDX)
                ld      b,a
                push    ix
                pop     hl                  ; HL = bounds source ptr
                call    ary_count_elems     ; -> DE=count, CF=overflow
                jp      c,aal_soor          ; site A: element count overflow
                ex      de,hl               ; HL = count
                ld      a,(iy+2)            ; TYPE
                call    elsize_from_type    ; A = elsize
                ld      d,0
                ld      e,a
                call    ary_mul16_checked   ; DE = data bytes; CF=overflow
                jp      c,aal_soor          ; site B: byte count overflow
                ld      (iy+5),e
                ld      (iy+6),d            ; DATA_BYTES
                ld      a,(ARY_NIDX)
                add     a,a
                add     a,6                 ; A = header size (6+2*ndim)
                ld      c,a
                ld      b,0                 ; BC = header size
                ld      l,(iy+3)
                ld      h,(iy+4)            ; HL = TAIL
                add     hl,bc               ; HL = data start
                jp      c,aal_oom
                ld      e,(iy+5)
                ld      d,(iy+6)            ; DE = DATA_BYTES
                add     hl,de               ; HL = data end (= new tail)
                jp      c,aal_oom
                push    hl                  ; [DEND]
                ld      de,2
                add     hl,de               ; +2: reserve the fresh terminator (ADD, so a wrap sets CF)
                jp      c,aal_oom_pop1      ; wrapped past $FFFF: OOM; aal_oom_pop1 pops [DEND]
                ex      de,hl               ; DE = candidate end
                ; ceiling = FRETOP: the array region may not grow past the string heap's low
                ; boundary. On a collision GC the heap once and retry before OOM; GC never
                ; touches array data, so CEND survives the retry and only FRETOP can move.
                ld      (iy+7),e
                ld      (iy+8),d            ; CEND = candidate end
                xor     a
                ld      (iy+9),a            ; RETRIED = 0
aal_ceil_try:
    IF CLEARPOOL
                ; The ceiling is the string pool floor (strheap_varceil), not FRETOP: GC moves
                ; FRETOP but not that boundary, so there is no GC retry here and the RETRIED
                ; slot goes unused. A failure stays ERR 7: an array that will not fit is out of
                ; memory, not out of string space. strheap_varceil touches neither IX nor IY.
                call    strheap_varceil     ; HL = the variable-region ceiling
                ; Reserve the machine stack under the ceiling: SP lives below CSP and
                ; strheap_varceil clamps to CSP itself, so without this the array region would
                ; grow through the live stack. The subtraction cannot wrap: the ceiling is a RAM
                ; address >= $8000, and a zero CSP leaves the clamp standing down.
                ; STK_EDGE_RESERVE is defined in basic/sysvars.inc. DE is loaded next.
                ld      de,-STK_EDGE_RESERVE
                add     hl,de               ; keep STK_EDGE_RESERVE below the ceiling
                call    sp_ceil             ; and below the live SP
    ELSE
                ld      hl,(FRETOP)         ; ceiling
    ENDIF
                ld      e,(iy+7)
                ld      d,(iy+8)            ; DE = CEND
                ex      de,hl               ; HL = candidate end, DE = ceiling
                or      a
                sbc     hl,de               ; HL = candidate_end - ceiling
                jr      c,aal_ceil_fits     ; candidate_end < ceiling -> fits
    IF CLEARPOOL
                jr      aal_oom_pop1
    ELSE
                ld      a,(iy+9)
                or      a
                jp      nz,aal_oom_pop1     ; already retried once -> genuine OOM
                ld      a,1
                ld      (iy+9),a
                push    ix                  ; guard IX: strheap_gc clobbers it
                call    strheap_gc
                pop     ix                  ; (aal_bounds_lp reads it)
                jr      aal_ceil_try
    ENDIF
aal_ceil_fits:
                ; --- fits: write the descriptor header (incl. cached stride) ---
                pop     hl                  ; [DEND] -> HL = data end (= new tail)
                ld      e,(iy+3)
                ld      d,(iy+4)            ; DE = TAIL
                push    hl                  ; re-guard data end for the terminator write
                or      a
                sbc     hl,de               ; HL = stride (data_end - TAIL)
                push    hl                  ; [STRIDE]  (stack, top->bottom: STRIDE,DEND)
                ex      de,hl               ; HL = TAIL (new descriptor base)
                ld      a,(iy+1)            ; name0 (B, stashed at iy+1)
                ld      (hl),a              ; name0
                inc     hl
                ld      a,(iy+0)            ; name1 (C, stashed at iy+0)
                ld      (hl),a              ; name1
                inc     hl
                ld      a,(iy+2)            ; TYPE
                ld      (hl),a              ; type
                inc     hl
                ld      a,(ARY_NIDX)
                ld      (hl),a              ; ndim
                inc     hl                  ; HL -> stride field
                pop     de                  ; [STRIDE] -> DE  (stack: DEND)
                ld      (hl),e              ; stride low
                inc     hl
                ld      (hl),d              ; stride high
                inc     hl                  ; HL -> bounds[0]
                ld      b,a                 ; A still = (ARY_NIDX), loaded for ndim
                or      a
                jr      z,aal_bounds_done
aal_bounds_lp:
                ; The source walks downward (bound 0 is at the high end of the caller's
                ; block); the destination fills ascending k.
                ld      a,(ix+0)
                ld      (hl),a
                inc     hl
                ld      a,(ix+1)
                ld      (hl),a
                inc     hl
                dec     ix
                dec     ix
                djnz    aal_bounds_lp
aal_bounds_done:
                ; HL = data start (the header+bounds walk landed exactly here)
                pop     de                  ; [DEND] -> DE = data end (= new tail)
                push    hl                  ; guard data start across the terminator write
                ex      de,hl               ; HL = data end
                ld      (hl),0              ; fresh 2-byte $0000 terminator
                inc     hl
                ld      (hl),0
                pop     hl                  ; HL = data start restored
                ld      c,(iy+5)
                ld      b,(iy+6)            ; BC = data bytes (already computed above)
                ld      a,b
                or      c
                jr      z,aal_zero_done     ; (defensive; data is never 0 in practice)
                ei                          ; a big fill is long; the ISR touches none of it
aal_zero_lp:
                ld      (hl),0
                inc     hl
                dec     bc
                ld      a,b
                or      c
                jr      nz,aal_zero_lp
aal_zero_done:
                di
                ld      e,(iy+3)
                ld      d,(iy+4)            ; DE = the new descriptor's base
                ld      hl,10
                add     hl,sp
                ld      sp,hl               ; deallocate the 10-byte frame
                ex      de,hl               ; HL = descriptor base (DE is clobbered by strheap_ctllim)
                ; a new array moved the region's end: refresh the pool's floor
                push    hl
                call    strheap_ctllim
                pop     hl
                scf
                ret
; --- aal_soor: the size-rule exit (docs/spec-basic-arrdim.md §3) ---
; An array whose element data would not fit a 16-bit byte count
; (elsize * PI(bound_k+1) > $FFFF) is rejected with `Subscript out of range`
; before any allocation, as the VG-8020 does (docs/arrdim-vg8020-characterization.md).
;
; This reuses the overflow carries of ary_count_elems (site A) and
; ary_mul16_checked (site B): the byte product exceeds $FFFF exactly when the
; element product overflows or when the `elsize *` step does.
;
; The carry checks below sites A/B (tail+header, +data bytes, the +2 terminator)
; stay `Out of memory`: they are address-space wraps, and anything reaching them
; has a byte count <= $FFFF.
;
; The auto-dim path reaches this through the same ary_alloc and needs it:
; `Q(1,1,1,1)=1` on an undeclared array asks for 11^4 * 8 = 117128 bytes
; (characterization §1.5).
;
; Reached only from sites A and B, both before the `push hl` that aal_oom_pop1
; undoes, so the 10-byte frame is the whole unwind, as for aal_oom.
aal_soor:
                ld      a,1                 ; ARY_ERR: Subscript out of range
                jr      aal_unframe
aal_oom_pop1:
                pop     hl                  ; discard [DEND]
aal_oom:
                ld      a,4                 ; ARY_ERR: Out of memory
aal_unframe:
                                            ; A is the ARY_ERR code and survives (ADD HL,SP touches no A;
                                            ; `or a` clears CF on every entry). HL is not a result here.
                ld      hl,10
                add     hl,sp
                ld      sp,hl               ; deallocate the 10-byte frame
                or      a                   ; CF clear
                ret

    IF CLEARPOOL
; --- sp_ceil: HL = min(HL, the call site's SP - STK_ALLOC_RESERVE) ----------
; (docs/spec-basic-deepexpr-guard.md §4.5)
; Both variable ceilings (scv_ceil_try, aal_ceil_try) are `strheap_varceil -
; STK_EDGE_RESERVE`, which is the live stack's floor only at statement level.
; Inside an expression SP is lower by everything the evaluator holds open, and
; a first-touch array is auto-DIMmed right there, so the ceiling is also the
; live SP less this tenant's own remaining depth. A refusal is the ordinary OOM
; exit (ERR 7); at statement level SP - STK_ALLOC_RESERVE lies above the static
; ceiling, which keeps binding. The reserve matches the VG-8020's auto-DIM edge,
; which follows the live stack.
;   in:  HL = the static ceiling.  out: HL = the lower of the two.
;   Clobbers DE and F; both callers reload DE (CEND) next.
; Evidence: scratchpad/deepexpr_run.out.
sp_ceil:
                ex      de,hl               ; DE = the static ceiling
                ld      hl,2-STK_ALLOC_RESERVE  ; +2: our own return address
                add     hl,sp               ; HL = the call site's SP - the reserve
                push    hl
                or      a
                sbc     hl,de               ; CF iff the SP ceiling is the lower
                pop     hl
                ret     c                   ; HL = the SP ceiling
                ex      de,hl               ; HL = the static ceiling
                ret
    ENDIF

; --- ary_resolve: BC=key, A=type; (ARY_NIDX)/(ARY_IDXP) prefilled by -------
; the caller (ary_parse_subs, main-ROM side). Out: HL=element address, A=0 (ok).
; On error A = the ARY_ERR code and HL is a dummy:
;   A=2 (Illegal function call) -- a negative subscript, caught before the
;     bound compare.
;   A=1 (Subscript out of range) -- wrong dimension count vs the descriptor's
;     ndim, or an index over its bound; also an auto-dim allocation whose
;     element data would not fit 16 bits (from aal_soor): `Q(1,1,1,1)=1` on an
;     undeclared array asks for 11^4 * 8 = 117128 bytes.
;   A=4 (Out of memory) -- an auto-dim allocation that would cross the ceiling.
; Scratch frame on the stack, IY-addressed, 6 bytes: OFFSET(2)/MULT(2)/ELSIZE(1)/
; NDIM(1), reserved after the ary_find/ary_alloc step; ary_alloc has its own
; separate frame, so the two do not nest.
; Clobbers A,B,C,D,E,H,L,IX,IY.
ary_resolve:
                call    ary_find            ; BC,A -> CF/HL; BC preserved, D = type on both exits
                jr      c,aryr_have_desc
                ; Auto-dim past four subscripts is always the size rule (every bound is
                ; 10: 11^5 = 161051 elements, 322102 B even at 2 B each), so it is
                ; answered here rather than walking a longer bound table. The VG-8020
                ; answers `Subscript out of range` for five or more subscripts. This
                ; is what keeps ARY_AUTODIM_BOUNDS four words long
                ; (docs/arrdim-c-vg8020-characterization.md §3).
                ld      a,(ARY_NIDX)
                cp      5
                ld      a,d                 ; TYPE (from ary_find); LD r,r' keeps the CP flags
                jp      nc,aryr_autodim_soor ; `jp`: the shared exit is past the resolve loop
                ld      ix,ARY_AUTODIM_BOUNDS+6 ; every bound = 10; IX = last word (downward walk, ndim<=4)
                call    ary_alloc           ; BC,A,IX -> HL=new desc+CF; else A=err(4)
                jp      nc,aryr_alloc_fail
                                            ; (falls into aryr_have_desc)
aryr_have_desc:                             ; the descriptor's own ndim/type rule from here
                ; HL = descriptor base (found or freshly auto-dim'd)
                dec     sp
                dec     sp
                dec     sp
                dec     sp
                dec     sp
                dec     sp                  ; reserve a 6-byte scratch frame
                ld      iy,0
                add     iy,sp               ; IY = frame base
                inc     hl
                inc     hl                  ; HL -> type field
                ld      a,(hl)
                call    elsize_from_type    ; A = elsize (not the raw type)
                ld      (iy+4),a            ; ELSIZE
                inc     hl                  ; HL -> ndim field
                ld      a,(ARY_NIDX)
                cp      (hl)
                jp      nz,aryr_wrongdim
                ld      a,(hl)
                ld      (iy+5),a            ; NDIM (loop counter)
                inc     hl
                inc     hl
                inc     hl                  ; HL -> bounds[0] (past the cached stride)
                xor     a
                ld      (iy+0),a
                ld      (iy+1),a            ; OFFSET = 0
                ld      a,1
                ld      (iy+2),a
                xor     a
                ld      (iy+3),a            ; MULT = 1
                ld      ix,(ARY_IDXP)       ; subscript 0 at the HIGH end
aryr_lp:
                ld      a,(iy+5)
                or      a
                jr      z,aryr_loop_done
                dec     a
                ld      (iy+5),a
                ld      e,(ix+0)
                ld      d,(ix+1)
                dec     ix
                dec     ix                  ; subscripts are walked downward
                ld      a,d
                and     $80
                jr      nz,aryr_neg         ; no outstanding push here
                ld      c,(hl)              ; bound_k low
                inc     hl
                ld      b,(hl)              ; bound_k high
                inc     hl                  ; BC=bound_k; HL=advanced bounds cursor
                push    hl                  ; [BND] guard across the range check + muls
                ld      a,e
                sub     c
                ld      a,d
                sbc     a,b                 ; CF set <=> DE(subscript) < BC(bound_k)
                jr      c,aryr_inrange
                ld      a,e
                cp      c
                jr      nz,aryr_oob         ; [BND] outstanding — aryr_oob pops it
                ld      a,d
                cp      b
                jr      nz,aryr_oob         ; [BND] outstanding — aryr_oob pops it
aryr_inrange:
                inc     bc                  ; BC = bound_k+1
                push    bc                  ; [BND1] bound_k+1 (stack: BND1,BND)
                ld      l,(iy+2)
                ld      h,(iy+3)            ; HL = MULT (old)
                call    ary_mul16_checked   ; DE = subscript*MULT (fits: bounded by the validated count)
                ld      l,(iy+0)
                ld      h,(iy+1)            ; HL = OFFSET (old)
                add     hl,de
                ld      (iy+0),l
                ld      (iy+1),h            ; OFFSET += subscript*MULT
                pop     de                  ; [BND1] = bound_k+1
                ld      a,(iy+5)
                or      a
                jr      z,aryr_mult_done    ; the last subscript's MULT is never read: skip
                ld      l,(iy+2)
                ld      h,(iy+3)            ; HL = MULT (old) again
                call    ary_mul16_checked   ; DE = MULT*(bound_k+1) (trusted to fit)
                ld      (iy+2),e
                ld      (iy+3),d            ; MULT updated
aryr_mult_done:
                pop     hl                  ; [BND] advanced bounds cursor restored
                jr      aryr_lp
aryr_loop_done:
                ; HL = data start (descriptor base + 6 + 2*ndim)
                push    hl                  ; guard data start
                ld      e,(iy+0)
                ld      d,(iy+1)            ; DE = final OFFSET
                ld      a,(iy+4)            ; A = ELSIZE
                ex      de,hl               ; HL = OFFSET
                ld      d,0
                ld      e,a                 ; DE = elsize (zero-extended)
                call    ary_mul16_checked   ; DE = OFFSET*elsize (fits: bounded by the validated data size)
                pop     hl                  ; HL = data start
                add     hl,de               ; HL = element address
                xor     a                   ; A = 0 (ok)
aryr_unframe:
                inc     sp
                inc     sp
                inc     sp
                inc     sp
                inc     sp
                inc     sp                  ; deallocate the 6-byte frame (INC SP:
                ret                         ; no register or flag effect)
; The error exits share the unframe above; SP, A, HL and the flags at `ret` are
; as each exit left them.
aryr_neg:
                ld      a,2                 ; ARY_ERR: Illegal function call (negative subscript)
                jr      aryr_err
aryr_oob:
                pop     hl                  ; balance the one outstanding [BND] push
aryr_wrongdim:
                ld      a,1                 ; ARY_ERR: Subscript out of range
aryr_err:
                ld      hl,0
                jr      aryr_unframe
aryr_autodim_soor:
                ld      a,1                 ; ARY_ERR: Subscript out of range; auto-dim past four
                                            ; subscripts (the size rule, as in aal_soor), no allocation
                                            ; attempted. Falls into the exit below.
aryr_alloc_fail:
                ; A holds the ARY_ERR code from ary_alloc; no frame was reserved yet
                ld      hl,0
                ret
