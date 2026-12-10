; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

;================================================================================
; tape.asm -- clean-room MSX cassette (tape) BIOS routines for C-BIOS v0.29 MSX1,
; plus the two other BIOS entries the same patch completes: LPTOUT and GTPAD /
; GTPDL.
;
; Self-contained: it assembles to only the bytes the patch adds (the repointed
; jump vectors LPTOUT $00A5, GTPAD/GTPDL $00DB/$00DE and the seven cassette
; vectors TAPION..STMOTR $00E1-$00F3, plus the routine bodies in spare ROM from
; FREE_ORG on). No C-BIOS source is needed; tools/build_patches.py slices the four
; changed regions out of the output.
;
; Everything here is either our own clean-room code (written against a black-box
; oracle, no disassembly -- see docs/clean-room-policy.md under tape/) or a
; published address (MSX hardware ports, BIOS work-area slots, and two layout
; facts of the baf2e9c6... v0.29 ROM). No stock-C-BIOS code appears.
;
; FSK at 1200 baud: a '0' bit is one cycle of the low frequency (~1200 Hz), a '1'
; bit is two cycles of the high frequency (~2400 Hz); the leader is a continuous
; high-frequency carrier. See docs/spec-cassette.md (under tape/).
;================================================================================

;--------------------------------------------------------------------------------
; Environment: published addresses, not code.
; MSX hardware ports + BIOS work area (MSX2 Technical Handbook / MSX Assembly
; Page), and FREE_ORG, the start of the unused 0x00 fill in page 0 that our code
; lands in.
;--------------------------------------------------------------------------------
PSG_REGS:       equ     $A0             ; PSG register-select write port
PSG_WRITE:      equ     $A1             ; PSG value write port (R15 = general-output port B)
PSG_STAT:       equ     $A2             ; PSG value read port (CAS-in on R14 bit 7)
BREAKX:         equ     $00B7           ; published BIOS entry: CF = Ctrl-STOP held,
                                        ; read from the matrix (interrupts may be off)
PPI_REGS:       equ     $AB             ; i8255 PPI control (BSR) register
PPI_PORTC:      equ     $AA             ; i8255 PPI Port C (motor bit 4, CASW bit 5)
; Active cassette-write timing table. Selecting a baud copies one of two
; reference tables, CS120 ($F3FC, 1200) or CS240 ($F401, 2400), into the active
; LOW/HIGH/HEADER slots ($F406/$F408/$F40A). Verified on a real VG-8020 as a
; black box: `SCREEN ,,,1` leaves the active LOW word at CS120 (53 5c), `SCREEN
; ,,,2` sets it to CS240 (25 2d). TAPOON reads the active LOW word (cas_baud) to
; honour the baud the system chose; there is no user-set flag. Layout: MSX2 Tech
; Handbook / MSX Assembly Page, corroborated by C-BIOS systemvars.asm.
CS120_LOW:      equ     $F3FC           ; 1200-baud reference: low-signal length word
CS240_LOW:      equ     $F401           ; 2400-baud reference: low-signal length word
ACT_LOW:        equ     $F406           ; active low-signal length word (the live baud)
; Oracle-sourced reference LOW words (black-box VG-8020, matching C-BIOS
; systemvars): CS120 = bytes 53 5C, CS240 = 25 2D. cas_seed writes these when the
; work area is blank; csav_speed then only picks which one is the active word.
CAS_LOW_1200:   equ     $5C53           ; CS120 reference low-signal length word (53 5C)
CAS_LOW_2400:   equ     $2D25           ; CS240 reference low-signal length word (25 2D)
LOWLIM:         equ     $FCA4           ; read discrimination threshold work byte
; CASBAUD: the resolved baud for one write session (0 = 1200, $FF = 2400).
; TAPOON computes it from the active table and TAPOUT/TAPOOF read it per byte, so
; the per-bit cost stays a single load. It sits on WINWID ($FCA5), a cassette READ
; var that is idle during a write. A cache only: the system's choice still lives
; in the active table, read at each TAPOON.
CASBAUD:        equ     $FCA5           ; = WINWID (resolved-baud cache; see above)
; Touch-panel coordinate latches: the work bytes GTPAD writes on a contacted sense
; and the X/Y sub-calls read back. Zeroed by cold-init, so an untouched panel
; reads 0. See gtpad below.
PADY:           equ     $FC9C           ; touch-panel latched Y (C-BIOS PADY)
PADX:           equ     $FC9D           ; touch-panel latched X (C-BIOS PADX)
; $09EE-$0D00 is 0x00 fill in all twelve C-BIOS main variants (MSX1/2/2+ x
; generic/EU/JP/BR); the MSX2 mains have content up to $09ED, so the MSX1-only
; gap start $09D9 is not universal.
FREE_ORG:       equ     $09EE           ; start of unused page-0 ROM fill (all variants)

; Printer (Centronics) interface ports -- MSX2 Technical Handbook Ch.5a §4.1:
; port 91H = 8-bit data latch; port 90H bit 0 (write) = STROBE*, active-low;
; port 90H bit 1 (read) = status, 0 = READY, 1 = BUSY. Used by lptout below.
PRN_DATA:       equ     $91             ; data latch (write)
PRN_STAT:       equ     $90             ; status (read bit1) / strobe (write bit0)
PRN_BUSY:       equ     %00000010       ; port 90H read bit 1: 1 = BUSY, 0 = READY

;--------------------------------------------------------------------------------
; Tuning constants.
;--------------------------------------------------------------------------------
CASW_1:         equ     $0B             ; PPI BSR command: Port C bit 5 := 1
CASW_0:         equ     $0A             ; PPI BSR command: Port C bit 5 := 0
MOTOR_ON:       equ     $08             ; PPI BSR command: Port C bit 4 := 0 (motor on)
MOTOR_OFF:      equ     $09             ; PPI BSR command: Port C bit 4 := 1 (motor off)

; djnz half-period iteration counts, solved from a T-state trace of the
; reference machine's own CSAVE waveform (a watchpoint on the PPI control
; register logging both edges of every cycle).
;
;                 short tone HI / LO      long tone HI / LO
;   VG-8020         740 / 756  (+16)       1492 / 1476  (-16)
;   zerobas         748 / 750  ( +2)       1504 / 1498  (  -6)
;
; The reference's high half is exactly 740 in every short cycle; all the variation
; is in the low half, because that is the half the `ret` and the caller's next
; `call` run inside.
; Model the trace fits: a djnz iteration costs 14 T (M1 contention), a high half
; carries 20 T of overhead and a plain low half 92 T, so half = 14*count + b.
; A bit's last low half carries the per-bit tail as well, b = 210.
;   CAS_HHALF  52 -> 748 high, 52-CAS_DUTY = 47 -> 750 low
;   CAS_LHALF 106 -> 1504 high, and 106-CAS_BITCOMP0 = 92 -> 1498 for a '0' bit
;   52-CAS_BITCOMP = 39 -> 756 for a '1' bit's last cycle and the byte boundary
; The corrections are iteration counts, not samples: a tail is a fixed T-state
; cost, so the same count is right at both bauds. Each must stay below the
; smallest half-period count in use (CAS_HHALF24 = 24) or the subtraction wraps.
; The 2400 baud counts are not measured against the reference (the trace is a
; 1200-baud CSAVE); only the identity CAS_LHALF24 == CAS_HHALF carries up to it.
; The waveform and the leader length are coupled: the reference-matching duty
; with a short leader is not decoded by the VG-8020, so shortening the leader far
; needs the waveform revisited. TAPOON's leader is the reference's HEADER x 1024
; cycles (15360 at 1200).
; Evidence: scratchpad/kwdrain_castrace.py.
CAS_HHALF:      equ     52              ; 1200 baud high tone ~2400 Hz half cycle
CAS_LHALF:      equ     106             ; 1200 baud low  tone ~1200 Hz half cycle
CAS_HHALF24:    equ     24              ; 2400 baud high tone ~4800 Hz half cycle
CAS_LHALF24:    equ     CAS_HHALF       ; 2400's low tone IS 1200's high tone --
                                        ; an identity, so it cannot drift apart

; The three low-half corrections, each solved from the model above. CAS_DUTY
; applies to every cycle (the ret/call overhead); the other two also absorb the
; per-bit tail on the two bit paths, which reach the next cycle differently.
CAS_DUTY:       equ     5               ; every low half: ret + the caller's call
CAS_BITCOMP:    equ     13              ; '1' bit and the stop-bit/byte boundary
CAS_BITCOMP0:   equ     14              ; '0' bit: its own tail, its own figure
; The byte boundary also carries TAPOUT's `call BREAKX` / `jr c`: call 18 + jp 11
; + in/and/or/out/in/and 64 + ret nz 12 + jr 8 = 113 T, eight 14 T iterations with
; the M1 waits. Its own figure, so the '1' bit's last cycle keeps CAS_BITCOMP;
; 21 < CAS_HHALF24 = 24.
CAS_BYTECOMP:   equ     CAS_BITCOMP + 8
; The leader's last cycle is followed by TAPOON's exit, the caller and TAPOUT's
; entry (di, push, BREAKX, cas_long) before the start bit's first edge: ~317 T more
; low half. 23 is the largest tail below CAS_HHALF24 = 24 (24 would wrap the djnz
; at 2400 baud).
CAS_LEADCOMP:   equ     23
; The start bit's tail (pop af, ld b, rra, push, push, jr, cas_long, ld e) makes
; its last low half longer than a 0 bit's.
CAS_STARTCOMP:  equ     12
CAS_FLUSHLEN:   equ     32              ; trailing carrier cycles flushed at TAPOOF

; TAPION lock: skip CAS_SKIP edges to clear the motor-restart spin-up, then
; average LOWLIM over CAS_RUNLEN leader halves. CAS_RUNLEN must stay 16 (the >>4
; LOWLIM scaling depends on it).
; CAS_SKIP must be long enough that the lock cannot complete inside the tail of
; the previous file. CSAVE writes the program's $0000 end-link and then seven $00
; bytes; a reader that stops at the end-link leaves them on the tape. A zero byte
; is ~26 halves with no flat, so a short skip locked inside them. The tail is ~182
; halves (+64 of TAPOOF's flush carrier on a tape we wrote) and silence follows
; it, so a lock needing 256+16 unbroken halves meets the gap, sees a flat and
; relocks on the real leader (>= 8000 halves). A per-half steadiness test was
; refused by real leaders (a leader half is 2-4 counts and any compare between
; halves shifts the next edge); only the lean edge count works.
; Evidence: scratchpad/csavetail_probe.out, scratchpad/tapion_trace.out.
CAS_SKIP:       equ     256
CAS_RUNLEN:     equ     16
CAS_VERIFY:     equ     128             ; short halves a lock must be followed by
; Leading-silence tolerance. A .cas rendered as audio has ~2 s of silence before
; the leader, and a real tape can have an arbitrary gap before the carrier. Before
; measuring, TAPION waits for the first real edge for as long as it takes, testing
; Ctrl-STOP on every flat timeout (~256 sample iterations each, ~3 ms).

CASIN_R14:      equ     14              ; PSG register holding CAS-in on bit 7

;================================================================================
; LPTOUT jump vector ($00A5), repointed into our code. C-BIOS ships it as a stub,
; so BDOS $05 LSTOUT / BASIC LPRINT produce nothing there; we supply a real LPTOUT
; below. $00A5 is a standard BIOS jump-table entry (C3 xx xx) in all 12 C-BIOS
; main ROMs, so overwriting its target is byte-safe (build-time asserted). See DESIGN.md "Scope".
;================================================================================
                org     $00A5
                jp      lptout          ; $00A5 LPTOUT

;================================================================================
; GTPAD ($00DB) / GTPDL ($00DE) jump vectors, repointed into our code. C-BIOS
; ships both as debug stubs that CHPUT the literal text "GTPAD"/"GTPDL" onto the
; screen, so BASIC's PAD()/PDL() get garbage. We supply real routines below. Both
; are standard C3-xx-xx JP entries in every C-BIOS main ROM (build-time asserted,
; tools/build_patches.py), so repointing their targets is byte-safe.
;================================================================================
                org     $00DB
                jp      gtpad           ; $00DB GTPAD
                jp      gtpdl           ; $00DE GTPDL

;================================================================================
; All seven cassette jump vectors ($00E1-$00F3), repointed into our code,
; including STMOTR ($00F3), so the patch relies on no stock-C-BIOS motor routine.
;================================================================================
                org     $00E1
                jp      tapion          ; $00E1 TAPION
                jp      tapin           ; $00E4 TAPIN
                jp      tapiof          ; $00E7 TAPIOF
                jp      tapoon          ; $00EA TAPOON
                jp      tapout          ; $00ED TAPOUT
                jp      tapoof          ; $00F0 TAPOOF
                jp      stmotr          ; $00F3 STMOTR

;================================================================================
; Routine bodies, in unused page-0 ROM.
;================================================================================
                org     FREE_ORG

;--------------------------------
; $00F3 STMOTR -- cassette motor control.
; The MSX motor relay is i8255 PPI Port C bit 4 (0 = on), driven through the PPI
; control register's Bit-Set/Reset mode, as CASW (Port C bit 5) is.
; In:      A = 0 stop; bit 7 set toggle; otherwise start (as the VG-8020: $80, $81,
;          $FE toggle there too, not only $FF; docs/bios/STMOTR.md R-SM-MOTOR)
; Out:     A = the PPI bit command left behind ($08 running, $09 stopped); F = $54 when it ends
;          stopped, $10 when a toggle starts it, else the flags AND A gives on the entry A.
;          BC, DE, HL kept.
; Changes: AF only  (so it is safe for the tape routines to call mid-operation)
stmotr:
                and     a               ; F = AND A's flags: the start answer; Z for A = 0
                jr      z,stmotr_off    ; A = 0 -> stop (F $54: an AND of 0)
                jp      p,stmotr_on     ; bit 7 clear -> start
                in      a,(PPI_PORTC)   ; bit 7 set -> toggle: read the Port C output latch
                and     $10             ; Z: running -> stop (F $54); NZ: stopped -> start (F $10)
                jr      z,stmotr_off
stmotr_on:                              ; must stay the fall-through of the toggle
                ld      a,MOTOR_ON      ; Port C bit 4 := 0
stmotr_out:
                out     (PPI_REGS),a
                ret
stmotr_off:
                ld      a,MOTOR_OFF     ; Port C bit 4 := 1
                jr      stmotr_out      ; shared out/ret tail

;--------------------------------
; cas_seed: seed-if-zero of the CS120/CS240 reference LOW words. A real MSX's
; main-BIOS cold-init fills these tables; the C-BIOS + zerobas-tape stack has no
; such cold-init, so a blank work area reads 0. TAPOON calls this first so the
; write stack has valid reference tables regardless of caller; BASIC (csav_speed)
; then only sets the active word. The pair is only ever both-blank or both-set, so
; CS120_LOW == 0 is a sufficient sentinel and a seeded table is left untouched.
; Changes: AF, HL
cas_seed:
                ld      hl,(CS120_LOW)
                ld      a,h
                or      l
                ret     nz              ; already seeded -> leave it
                ld      hl,CAS_LOW_1200
                ld      (CS120_LOW),hl
                ld      hl,CAS_LOW_2400
                ld      (CS240_LOW),hl
                ret

;--------------------------------
; cas_baud: detect the active write baud from the cassette work area. Compare the
; active LOW word with CS240: a match means 2400; anything else (a CS120 match or
; an unrecognised value) is the MSX-standard 1200. TAPOON's cas_seed guarantees
; CS120/CS240 hold their reference words first, so an unselected baud (active
; still 0) matches neither table and gives 1200. Runs before the motor is on, so
; its time is free.
; Out:     Z set => 1200 (A = 0), Z clear (NZ) => 2400 (A = $FF).
; Changes: AF, DE, HL
cas_baud:
                ld      hl,(ACT_LOW)
                ld      de,(CS240_LOW)
                or      a
                sbc     hl,de           ; HL = 0 <=> 2400
                ld      a,h
                or      l
                sub     1               ; CF <=> HL was 0
                sbc     a,a             ; $FF + NZ (2400), or 0 + Z (1200)
                ret

;--------------------------------
; cas_short / cas_long: load C with the high-/low-tone half-period count for the
; active write baud. TAPOON resolved the baud once (cas_baud -> CASBAUD); reading
; the cached byte keeps the per-bit cost to a single load, so the inter-cycle gap
; stays small enough for the FSK to read back at 2400.
; Changes: AF, C
cas_short:
                ld      a,(CASBAUD)
                or      a
                ld      c,CAS_HHALF
                ret     z
                ld      c,CAS_HHALF24
                ret
cas_long:
                ld      a,(CASBAUD)
                or      a
                ld      c,CAS_LHALF
                ret     z
                ld      c,CAS_LHALF24
                ret

;--------------------------------
; cas_cycle: emit one full square-wave cycle on CAS-out.
; Input:   C = half-period djnz count (from cas_short / cas_long)
; Changes: AF, B  (preserves C, DE, HL)
cas_cycle:
                ld      a,CASW_1
                out     (PPI_REGS),a
                ld      b,c
cas_cycle_h:    djnz    cas_cycle_h
                ld      a,CASW_0
                out     (PPI_REGS),a
                ld      a,c
                sub     CAS_DUTY        ; the ret/call overhead lands
                ld      b,a             ; in the low half of every cycle
cas_cycle_l:    djnz    cas_cycle_l
                ret

;--------------------------------
; cas_cycle_last: cas_cycle for the final cycle of a data bit. The low half is
; shortened by E because the per-bit tail (pop/pop/djnz/rra/push/push/jr/call)
; runs after the line goes low and before the next cycle raises it, so that time
; is part of this half-period.
; In: C = half-period count, E = the tail to subtract (CAS_BITCOMP/CAS_BITCOMP0).
; TAPOUT's BIOS contract is "Changes: all", so E is ours to use.
; Only the final cycle of a bit, the leader's last cycle and the start bit are
; compensated: a `1` bit's first cycle is followed by a bare `call cas_cycle` and
; the rest of the leader loop measures clean, so they keep the plain routine.
; Input/Output/Changes as cas_cycle.
cas_cycle_last:
                ld      a,CASW_1
                out     (PPI_REGS),a
                ld      b,c
cas_cyl_h:      djnz    cas_cyl_h
                ld      a,CASW_0
                out     (PPI_REGS),a
                ld      a,c
                sub     e               ; E = this path's tail, set by the caller
                ld      b,a
cas_cyl_l:      djnz    cas_cyl_l
                ret

;================================
; Clean-room cassette READ path.
;
; CAS-in is PSG register 14 bit 7. We latch R14 once (OUT PSG_REGS,14) and then
; sample its read port (IN PSG_STAT) bit 7.
;
; The reader is baud-agnostic: TAPION measures the leader's half-period and
; derives the discrimination threshold (LOWLIM); TAPIN then classifies each half
; as short (high freq, a '1' carrier half) or long (low freq, a '0' carrier
; half). A '0' bit = one long cycle (2 long halves); a '1' bit = two short
; cycles (4 short halves). Byte framing: start(0)/8 data LSB-first/stop(1).
;================================

;--------------------------------
; cas_level: select PSG R14 (so IN (PSG_STAT) returns the CAS-in byte) and read
; the current CAS-in level.
; Out:     D = level (bit 7: $00 or $80).   Changes: AF, D
cas_level:
                ld      a,CASIN_R14
                out     (PSG_REGS),a
                in      a,(PSG_STAT)
                and     $80
                ld      d,a
                ret

;--------------------------------
; Ctrl-STOP is tested by calling BREAKX directly and returning with Cy set while
; the key is still down, as the VG-8020's TAPION, TAPIN and TAPOUT do; BASIC's
; raise_error does the wait for the key to be released (basic/interp.asm).

;--------------------------------
; cas_half: time one CAS-in half-period -- wait for the next edge, counting.
; Direction-aware: a single "compare to previous level" loop (AND $80 / CP D)
; costs ~45 T per iteration; splitting the wait into a currently-low and a
; currently-high branch lets the hot path test bit 7 with ADD A,A (bit 7 -> CF),
; dropping it to ~36 T. More iterations per half give finer resolution, which
; matters at fast bauds: at 3744 a leader half is only ~3 counts and a data '0'
; half ~6. The leader-measured LOWLIM self-calibrates to whatever counts result.
; In:      D = current CAS-in level (bit 7: $00 or $80)
; Out:     D = new level; B = iteration count to the edge (starting at 1); CF set on timeout.
; Changes: AF, B, D   (R14 must already be latched)
; Evidence: probes/tape/bios_probe_tapdiff.py, scratchpad/tapdiff_break3.out.
cas_half:
                ld      b,1
                bit     7,d
                jr      nz,cas_half_hi
cas_half_lo:                            ; level low: count until a rising edge
                in      a,(PSG_STAT)
                add     a,a             ; bit 7 -> CF
                jr      c,cas_half_hiset ; CF=1 -> went high (edge)
                inc     b
                jp      nz,cas_half_lo
                scf                     ; counter wrapped -> timeout
                ret
cas_half_hi:                            ; level high: count until a falling edge
                in      a,(PSG_STAT)
                add     a,a             ; bit 7 -> CF
                jr      nc,cas_half_loset ; CF=0 -> went low (edge)
                inc     b
                jp      nz,cas_half_hi
                scf                     ; counter wrapped -> timeout
                ret
cas_half_hiset:
                ld      d,$80           ; new level high
                or      a               ; CF = 0
                ret
cas_half_loset:
                ld      d,$00           ; new level low
                or      a               ; CF = 0
                ret

;--------------------------------
; cas_islong: classify the last half-period (count in B) as long or short.
; LOWLIM is in quarter-count units, so B*4 is compared against it: at fast bauds
; short/artifact/long counts differ by only ~3, and an integer threshold cannot
; land between the ~1.5x transition artifact and a real ~2x long.
; Out:     CF = 1 if long (low-freq half), 0 if short. Changes: AF (B, D, HL kept)
cas_islong:
                ld      a,b
                add     a,a             ; B*2
                add     a,a             ; B*4
                push    hl
                ld      hl,LOWLIM
                sub     (hl)            ; CF=1 if B*4 < LOWLIM (short)
                pop     hl
                ccf                     ; CF=1 if B*4 >= LOWLIM (long)
                ret

;--------------------------------
; cas_readbit: read one (already aligned) data-bit cell.
; Out:     CF = bit value (0 or 1)
; Changes: AF, B, D   (mid-byte timeouts fall through as a '1', never hang)
cas_readbit:
                call    cas_half        ; first half of the cell
                call    cas_islong      ; long -> '0'
                jr      c,cas_readbit_0
                call    cas_half        ; short -> '1': 2 high cycles = 4 halves
                call    cas_half
                call    cas_half
                scf                     ; CF = 1
                ret
cas_readbit_0:
                call    cas_half        ; long -> '0': 1 low cycle = 2 halves
                or      a               ; CF = 0
                ret

;--------------------------------
; $00E1 TAPION
; Turns the motor on and locks onto the leader tone, deriving the baud
; discrimination threshold (LOWLIM) by measuring the leader's half-period.
; Output:  CF = set if failed (no tape / no leader)
; Changes: all
tapion:
                call    stmotr_on       ; motor on -> inserted tape plays
                di
                call    cas_level       ; D = current CAS-in level
                ; Lock onto a sustained leader carrier, tolerating silence and
                ; transients wherever they fall. A .cas rendered as audio has ~2 s
                ; of silence before a leader and ~1 s between blocks; a mid-tape
                ; motor restart injects a flat patch, a stray ~100-count half, and
                ; chatter. The carrier can also come before the silence (the
                ; previous block's stop bits), so a one-shot "wait then skip" would
                ; latch onto the stop bits and measure across the gap.
                ;
                ; So: (1) wait for a real edge, until Ctrl-STOP; (2) skip
                ; CAS_SKIP edges to clear the spin-up transient / stray halves; (3)
                ; measure CAS_RUNLEN clean halves into LOWLIM. A flat during the
                ; skip or the measure means we latched onto stop bits / chatter,
                ; not a real leader -- restart from the wait. Only a run of
                ; CAS_SKIP+CAS_RUNLEN consecutive carrier halves is averaged, so a
                ; stray boundary half never enters LOWLIM. The loops stay lean so
                ; their per-half overhead matches TAPIN's (a heavier loop biases
                ; the counts, and thus LOWLIM).
tapion_relock:
                ; A silent tape is waited on, not failed: the VG-8020 searches
                ; past the last file until Ctrl-STOP. Every flat timeout (~3 ms of
                ; silence) tests Ctrl-STOP, so a short press is not missed; a real
                ; edge leaves at once, so the test costs nothing on carrier.
                ; Evidence: scratchpad/tapenext_b.out.
tapion_wait:
                call    cas_half        ; CF set = flat (silence / spin-up)
                jr      nc,tapion_skip0 ; a real edge -> carrier present
                call    BREAKX          ; CF = Ctrl-STOP (returns at once, the key down)
                ret     c               ; -> fail: the caller's Device I/O error
                jr      tapion_wait
tapion_skip0:
                ld      b,CAS_SKIP & $FF ; clear the spin-up transient (0 = 256)
tapion_skip:
                push    bc
                call    cas_half
                pop     bc
                jr      c,tapion_relock ; flat mid-skip -> not a sustained leader
                djnz    tapion_skip
                ld      hl,0            ; sum CAS_RUNLEN clean leader half-periods
                ld      c,CAS_RUNLEN
tapion_meas:
                call    cas_half
                jr      c,tapion_relock ; flat mid-measure -> restart (don't average it)
                ld      a,l
                add     a,b
                ld      l,a
                jr      nc,tapion_nocy
                inc     h
tapion_nocy:
                dec     c
                jr      nz,tapion_meas
tapion_haveavg:
                ; LOWLIM = 1.75 * avg-short, kept in quarter-count units for
                ; fractional precision (HL holds the sum of 16 shorts, so avg =
                ; HL/16 and 1.75*avg*4 = 7*HL/16). A real long half is ~2x short;
                ; the single transition half at each leader->data / stop->start
                ; boundary measures ~1.5x, so a threshold at 1.75x rejects it with
                ; symmetric margin. cas_islong compares B*4 against this.
                ld      b,h             ; BC = sum, not DE: D is cas_half's current
                ld      c,l             ; LEVEL, and the verify below measures with it
                add     hl,hl           ; 2*sum
                add     hl,hl           ; 4*sum
                add     hl,hl           ; 8*sum
                or      a               ; clear carry for sbc
                sbc     hl,bc           ; 7*sum
                ld      b,4             ; >>4  -> 7*sum/16
tapion_avg:
                srl     h
                rr      l
                djnz    tapion_avg
                ld      a,l
                ld      (LOWLIM),a
                ; Verify it is a leader, not data. The skip + measure above accept
                ; any carrier without a flat, so a TAPION called while the previous
                ; file's data / stop bits are still playing (a game loader calling
                ; it straight after BASIC's own load) would lock onto data, set a
                ; long-half LOWLIM, and the next TAPIN would fail. Data cannot hold
                ; CAS_VERIFY short halves in a row (every byte has a long-half
                ; start bit; the longest run is ~40); a real leader has thousands.
                ; A long half or a flat -> relock.
                ; The check is on full cycles, both ways. Called deep inside data,
                ; the measure can average a run of long halves (zero bits): LOWLIM
                ; comes out ~1.75 x long, every half classifies short, and an upper
                ; bound alone passes on data. A per-half lower bound refused real
                ; leaders: their halves alternate (4,2,4,2) and the arithmetic
                ; above eats most of the half in progress. A cycle (two halves) is
                ; stable, and the window is a ratio, so it is scale-free:
                ; LOWLIM = 3.5 x the average cycle, and a leader cycle (1.0) must
                ; satisfy cycle*2 < LOWLIM (< 1.75: a 0-bit cycle, 2.0, is data)
                ; and cycle*4 >= LOWLIM (>= 0.875: a 1-bit cycle in a long-half
                ; lock, 0.5, is data). The half in progress is discarded first
                ; (the settle half), and the verify spans CAS_VERIFY / 2 cycles.
                ; Evidence: scratchpad/taplead_bvals.out.
                ld      hl,LOWLIM       ; (the sum is spent; HL is free)
                call    cas_half        ; settle a whole cycle: the half the arithmetic
                call    cas_half        ; ate, and the next (one settle half left the
                                        ; first verified cycle short); a flat here
                                        ; is caught by the verify's own first call
                                        ; Evidence: scratchpad/taplead_cycles.out.
                ld      c,CAS_VERIFY / 2
tapion_verify:
                call    cas_half
                jr      c,tapion_relock ; flat -> not a sustained leader
                ld      e,b             ; the cycle's first half
                call    cas_half        ; (keeps C, E, HL)
                jr      c,tapion_relock
                ld      a,b
                add     a,e             ; A = one full cycle, in counts
                jr      c,tapion_relock ; > 255: a dropout, not a leader
                add     a,a             ; cycle * 2
                jr      c,tapion_relock ; > 127: certainly too long
                cp      (hl)
                jr      nc,tapion_relock ; cycle >= 1.75 x avg: a 0-bit / start bit
                add     a,a             ; cycle * 4 (no carry for any lock LOWLIM < 224)
                cp      (hl)
                jr      c,tapion_relock ; cycle < 0.875 x avg: the lock averaged LONG halves
                dec     c
                jr      nz,tapion_verify
                ret                     ; CF = 0 -- the last `cp` passed: locked
;--------------------------------
; $00E4 TAPIN
; Read one framed byte from the tape (requires a prior TAPION).
; Output:  A = byte read; CF = set on error/timeout
; Changes: all
tapin:
                ; Ctrl-STOP between bytes breaks the read, as on the VG-8020. Tested before
                ; the hunt, which only looks for a long half.
                ; Evidence: scratchpad/casrbrk_diag2.out.
                call    BREAKX          ; CF = Ctrl-STOP (returns at once, the key down)
                ret     c
                call    cas_level       ; D = current level
                ld      hl,0            ; 16-bit start-bit hunt timeout
tapin_hunt:                             ; (must outlast a full ~2 s leader)
                call    cas_half
                ret     c
                call    cas_islong      ; long half -> start bit (a '0')
                jr      c,tapin_start
                dec     hl
                ld      a,h
                or      l
                jr      nz,tapin_hunt
                scf                     ; no start bit found
                ret
tapin_start:
                call    cas_half        ; consume the start bit's 2nd half
                ret     c
                ld      e,0             ; assemble 8 data bits, LSB first
                ld      c,8
tapin_bit:
                call    cas_readbit
                rr      e               ; CF (this bit) -> top of E
                dec     c
                jr      nz,tapin_bit
                ld      a,e
                or      a               ; CF = 0: success
                ret

;--------------------------------
; $00E7 TAPIOF
; Stops reading from the tape: motor off, interrupts back on. A, F, BC, DE and HL are kept, as
; the VG-8020's (docs/bios/TAPIOF.md R-TI-KEEP).
tapiof:
                push    af
                call    stmotr_off      ; motor off -- touches A / F only
                pop     af
                ei
                ret

;--------------------------------
; $00EA TAPOON
; Turns on the cassette motor and writes the header.
; Input:   A  = zero for short header, non-zero for long header
; Output:  CF = reset (success)
; Changes: all
tapoon:
                push    de              ; DE kept, as the VG-8020's (docs/bios/TAPOON.md R-TN-DE)
                push    af              ; remember long/short selector
                ; Resolve the baud before the motor is on: cas_baud's cost must not
                ; lengthen the motor-on -> leader gap, or at 2400 the spin-up transient
                ; shifts and the mid-tape TAPION re-lock on the next block fails.
                call    cas_seed        ; ensure CS120/CS240 hold their reference words
                call    cas_baud        ; resolve the system baud from the work area
                ld      (CASBAUD),a     ; cache it for this session (0=1200, $FF=2400)
                di                      ; waveform timing must not be jittered
                ; One write to Port C, as the VG-8020 leaves it (docs/bios/TAPOON.md R-TN-PORT):
                ; bits 6-7 kept, bit 4 := 0
                ; (motor on), bit 5 := 0 (CAS-out low), low nibble (keyboard row select)
                ; := 7. Interrupts are off first so the timer's key scan cannot rewrite
                ; the row select.
                in      a,(PPI_PORTC)
                and     $C0
                or      7
                out     (PPI_PORTC),a
                ; The motor runs silent for 0.567 s before the leader, as on the VG-8020.
                ; 2 x 33827 x 30 T = 2.03 M T-states = 0.567 s at 3.58 MHz; 30 T, not 26,
                ; because the MSX adds one wait state to every M1.
                ; Evidence: scratchpad/savecas_len_after.out, scratchpad/tapoon_delay_run1.out.
                ld      e,2
tpo_dly1:
                ld      bc,33827
tpo_dly2:
                dec     bc
                ld      a,b
                or      c
                jr      nz,tpo_dly2
                dec     e
                jr      nz,tpo_dly1
                call    cas_short       ; C = leader carrier half (cached baud)
                ; The leader is HEADER x 256 cycles (short) or x 1024 (long), HEADER being
                ; 15 at 1200 baud and 31 at 2400, as on the VG-8020 and CF-3300. Taken from
                ; the resolved baud, not the work-area cell: CSAVE ,n / SCREEN ,,,n set
                ; only ACT_LOW.
                ; cas_short left A = CASBAUD (0 = 1200, $FF = 2400): D = 15 + (A and 16)
                ; Evidence: scratchpad/leader_count_run1.out.
                and     16
                add     a,15
                ld      d,a
                ld      e,0             ; DE = HEADER x 256: the short leader
                pop     af
                or      a               ; selector zero -> short header
                jr      z,tapoon_emit
                sla     d
                sla     d               ; DE = HEADER x 1024: the long leader
tapoon_emit:
                dec     de              ; the last cycle is cas_cycle_last's
tpo_emit:
                call    cas_cycle
                dec     de
                ld      a,d
                or      e
                jr      nz,tpo_emit
                ld      e,CAS_LEADCOMP
                call    cas_cycle_last  ; its low half carries the exit + TAPOUT's entry
                or      a               ; CF = 0: success
                pop     de
                ret

;--------------------------------
; $00ED TAPOUT
; Writes data to the tape.
; Input:   A  = data to write
; Output:  CF = set if failed: Ctrl-STOP held (that byte not written)
; Changes: all
; Frames A as: start bit (0), 8 data bits LSB-first, 2 stop bits (1).
; Ctrl-STOP breaks a tape write, as on the VG-8020; STOP alone does not (that is
; BREAKX's own test). Tested once per byte, at the byte boundary (CAS_BYTECOMP).
; Evidence: scratchpad/caswbrk_diag4.out.
tapout:
                di
                push    af              ; save the data byte across cycle calls
                call    BREAKX          ; CF = Ctrl-STOP held
                jr      c,tapout_brk
                call    cas_long        ; start bit = '0' = one low-freq cycle
                ld      e,CAS_STARTCOMP
                call    cas_cycle_last  ; its low half carries the bit loop's entry
                pop     af
                ld      b,8             ; 8 data bits, LSB first
tapout_bit:
                rra                     ; next data bit -> CF (A rotated)
                push    af              ; preserve A and the rotation carry
                push    bc              ; preserve bit counter (cas_cycle uses B)
                jr      c,tapout_one
                call    cas_long        ; '0' bit: one low-freq cycle
                ld      e,CAS_BITCOMP0
                call    cas_cycle_last  ; the bit's last cycle
                jr      tapout_next
tapout_one:
                call    cas_short       ; '1' bit: two high-freq cycles
                call    cas_cycle       ; first cycle: measures clean, uncompensated
                ld      e,CAS_BITCOMP
                call    cas_cycle_last  ; the bit's last cycle
tapout_next:
                pop     bc
                pop     af
                djnz    tapout_bit
                call    cas_short       ; 2 stop bits = four high-freq cycles
                call    cas_cycle
                call    cas_cycle
                call    cas_cycle
                ; The byte boundary is a tail too, a longer one than a bit boundary: this
                ; cycle is followed by `or a`, `ret` and the next tapout's `di` / `push af`
                ; / `call cas_long` before any line change, so it is compensated as well.
                ld      e,CAS_BYTECOMP  ; includes the BREAKX test
                call    cas_cycle_last
                or      a               ; CF = 0: success
                ret
; Ctrl-STOP: Cy set, returned at once with the key still down, as the VG-8020's.
; The wait for the release is raise_error's (error 19).
tapout_brk:
                pop     de              ; drop the byte (CF kept)
                ret

;--------------------------------
; $00F0 TAPOOF
; Stops writing on the tape: flush a trailing carrier, motor off.
; A, F, BC, DE and HL are kept and CAS-out (Port C bit 5) is left as it was on entry, as the
; VG-8020's (docs/bios/TAPOOF.md R-TO-KEEP / R-TO-MOTOR).
tapoof:
                push    af
                push    bc
                push    de              ; (HL: the flush never touches it)
                in      a,(PPI_PORTC)
                push    af              ; CAS-out as it was on entry
                call    cas_short       ; flush a short trailing carrier (cached baud)
                ld      e,CAS_FLUSHLEN  ; (E alone counts: DE is restored below)
tapoof_lp:
                call    cas_cycle
                dec     e
                jr      nz,tapoof_lp    ; (the flush ends with CAS-out low)
                pop     af
                and     $20
                jr      z,tapoof_lo
                ld      a,CASW_1
                out     (PPI_REGS),a    ; ...high again, as it was on entry
tapoof_lo:
                pop     de
                pop     bc
                pop     af
                jp      tapiof          ; motor off, A / F kept, interrupts on (out of jr range)

;================================================================================
; $00A5 LPTOUT -- send one character to the Centronics printer port.
;
; Protocol (MSX2 Technical Handbook Ch.5a §4.1, "Printer interface"): wait until
; port 90H bit 1 (READ) is 0 (READY), latch the byte to port 91H, then pulse the
; active-low STROBE* on port 90H bit 0: assert with a $00 write, release with a
; $FF write. The whole-byte $00/$FF writes reproduce the on-the-wire sequence
; observed on real hardware (docs/archive/disk/tier2-lstout-characterisation.md §3.2).
;
; The wait can be left with Ctrl-STOP (BREAKX is polled in it), as on the VG-8020
; (docs/bios/LPTOUT.md R-LO-F);
; with no printer the port reads BUSY forever. Held -> CY set, nothing sent.
; In:      A = character to print
; Out:     CY reset = sent; CY set = CTRL-STOP while waiting (nothing sent)
; Changes: F only. A and every other register are preserved. The char is saved
;          in B (restored) because reading the status port clobbers A.
; Evidence: scratchpad/outdlp_fail_probe.py.
lptout:
                push    bc
                ld      b,a             ; save char (A must be preserved on return)
lptout_wait:
                call    BREAKX          ; CTRL-STOP leaves the wait
                jr      c,lptout_stop
                in      a,(PRN_STAT)    ; 90H read: bit 1 = status
                and     PRN_BUSY
                jr      nz,lptout_wait  ; 1 = BUSY -> spin until READY (0)
                ld      a,b
                out     (PRN_DATA),a    ; 91H: latch the data byte
                xor     a
                out     (PRN_STAT),a    ; 90H <- $00: STROBE* asserted (bit0 = 0)
                dec     a               ; A = $FF
                out     (PRN_STAT),a    ; 90H <- $FF: STROBE* released (bit0 = 1)
                ld      a,b             ; restore the character to A
                pop     bc
                and     a               ; CY = 0 (success); AND's flags on A (H set), as the VG-8020
                ret
lptout_stop:
                ld      a,b             ; A kept, as the VG-8020's
                pop     bc
                scf                     ; CY = 1: not sent
                ret

;================================================================================
; General-purpose joystick-port I/O for the analog input devices, shared by
; GTPDL and GTPAD. The PSG's second 8-bit port (register 15, output) drives the
; two joystick connectors; register 14 (input) reads the one the select bit
; points at. Source for the wiring: MSX2 Technical Handbook ch.5 (figs. 5.21/5.22),
; corroborated by our own black-box oracle characterisation:
;
;   R15 b6 = 0  -> R14 b0..b5 read joystick port 1 terminals 1,2,3,4,6,7
;   R15 b6 = 1  -> ... port 2
;   R15 b4      -> port-1 8th terminal (the pulse/clock output line)
;   R15 b5      -> port-2 8th terminal
;   R15 b7      -> keep 1 (kana lamp off); R15 b0..b3 = terminals 6/7 outputs
;
; No reference ROM was read: the bit meanings are the published PSG-port map and
; the pin identities were recovered from openMSX as a black box, the same footing
; as the cassette FSK derivation above.
;================================================================================

;--------------------------------
; psg_r15: write A to PSG register 15 (the output port).  Changes: AF
; Evidence: scratchpad/i2_input_notes.md.
psg_r15:
                push    af
                ld      a,15
                out     (PSG_REGS),a    ; select R15
                pop     af
                out     (PSG_WRITE),a   ; R15 <- A
                ret

;--------------------------------
; $00DE GTPDL -- read one paddle (a dial that turns a variable resistor). The
; paddle is a retriggerable one-shot (TH fig. 5.24): pulse the port's 8th terminal and the dial
; answers on its data terminal, held for 10 us..3 ms in proportion to the angle.
; GTPDL times that pulse, ~11.8 us per count, capping at 255, which is also the
; idle reading when no paddle pulls the line.
;
; PDL index -> terminal (from TH's published circuit and our black-box mirror
; test): odd index = port 1, even = port 2, and paddle k (1..6)
; of that port answers on R14 bit (k-1).
;
; In:  A = paddle number 1..12
; Out: A = 0..255   (255 = at rest / no device)
; Changes: AF, BC, HL   (IX/IY/DE preserved; the BASIC wrapper guards IX anyway)
gtpdl:
                dec     a               ; 0..11
                ld      l,a             ; L = index-1
                srl     a               ; A = terminal bit position 0..5 = (n-1)>>1
                ld      b,a
                inc     b
                ld      a,$80           ; bit+1 left rotations of $80 leave 1<<bit
gtpdl_mk:
                rlca
                djnz    gtpdl_mk
                ld      h,a             ; H = R14 mask for this paddle's terminal
                bit     0,l             ; index-1 bit0: 0 -> port 1 (odd n), 1 -> port 2
                ld      a,$BF           ; port 1 8th-terminal HIGH: b7=1 b6=0(if1) b5=1 b4=1
                ld      c,$AF           ; port 1 8th-terminal LOW : b4=0
                jr      z,gtpdl_go
                ld      a,$FF           ; port 2 8th-terminal HIGH: b7=1 b6=1(if2) b5=1 b4=1
                ld      c,$DF           ; port 2 8th-terminal LOW : b5=0
gtpdl_go:
                ; A = 8th-terminal-high value, C = 8th-terminal-low value, H = mask.
                ; The one-shot triggers on the 8th terminal's HIGH->LOW edge and
                ; then holds its data terminal high for the dial-proportional time
                ; while the 8th terminal stays low; GTPDL counts that window. (Edge and levels
; recovered from the openMSX device as a black box; nothing plugged idles high
; -> 255.)
                di                      ; the count is a real-time measurement
                ld      b,a             ; B = 8th-terminal-high value
                ld      a,15
                out     (PSG_REGS),a    ; select R15 (once, for all three writes)
                ld      a,c
                out     (PSG_WRITE),a   ; 8th terminal low  (defined start level so the
                                        ;  next write is always a real rising edge)
                ld      a,b
                out     (PSG_WRITE),a   ; 8th terminal high -> RISING edge. A touch panel
                                        ;  starts its conversion here, so its EOC line
                                        ;  reads low through the count (-> PDL 0), while a
                                        ;  paddle ignores it. All three writes precede the
                                        ;  paddle's trigger below, so its window is unmoved.
                ld      a,c
                out     (PSG_WRITE),a   ; 8th terminal low -> FALLING edge (paddle trigger);
                                        ;  hold low across the count
                ld      a,14
                out     (PSG_REGS),a    ; select R14 for the read loop
                ; The loop is timed: openMSX holds the dial's data terminal high for a fixed
                ; window and count = window / loop-time, so the loop time sets the 0..255
                ; scale. The body is 36 T/iteration (in 11 + and 4 + jr-nt 7 + dec 4 +
                ; jp 10), which puts a centred paddle on 128 and caps at 255. jp (a flat
                ; 10 T) rather than jr keeps the period at exactly 36.
                ld      c,255           ; count DOWN so 255 iterations = the cap
gtpdl_loop:
                in      a,(PSG_STAT)    ; read R14                          (11)
                and     h               ; isolate this paddle's terminal    (4)
                jr      z,gtpdl_done    ; low -> one-shot expired -> stop    (7/12)
                dec     c               ; one more count                    (4)
                jp      nz,gtpdl_loop   ; until the window caps at 255       (10)
gtpdl_done:                             ; count = 255 - c (c=0 on the cap path)
                ld      a,c
                cpl                     ; = 255 - c (F is not GTPDL's answer)
                ei
                ret

;--------------------------------
; $00DB GTPAD -- read the touch panel (a NEC uPD7001 4-channel serial ADC). The
; caller contract is TH's (List 5.8: sense with A&3 = 0, then read X / Y); the
; serial protocol is the uPD7001 datasheet's (1982 NEC Microcomputer Catalog).
; The pin map is measured: the VG-8020's I/O port traffic during each PAD(n),
; ports only, no ROM byte. Port 1:
;   R15 (out): b0 = SCK (terminal 6), b1 = DI (terminal 7, the channel select),
;              b4 = /CS (terminal 8, low = selected)
;   R14 (in):  b0 = pen contact (terminal 1, low = touched), b1 = end of
;              conversion (terminal 2), b2 = SO (terminal 3), b3 = the pen SWITCH
;              (terminal 4, low = pressed)
; Port 2 by the same terminals: SCK b2, DI b3, /CS b5 (no port-2 trace exists).
;
; A = device*4 + sub:  device 0/1 = touch panel 1/2; sub 0 sense (report whether
; the panel is contacted, $FF/$00), 1 = X (channel 0), 2 = Y (channel 3), 3 =
; button ($FF pressed else $00). BASIC passes 0..7 only; ids 8..19 (light pen,
; mouse) are not supported -> 0.
;
; A frame: wait for end-of-conversion, select with SCK high and DI set, then
; eight times SCK low / read SO / SCK high, then deselect. The value read is the
; conversion the PREVIOUS frame's DI chose (DI 0 = X, DI 1 = Y), so three frames
; give X and Y: discard (select X), X (select Y), Y.
;
; The X/Y latch (TH List 5.8, matched to the VG-8020): a `sense` (sub 0) that finds the panel contacted runs the
; conversion and stores the coordinates in PADX/PADY; a sense that finds it NOT
; contacted leaves them untouched. The X/Y sub-calls just read PADX/PADY. So X/Y
; report the last contacted reading, even for an empty port, and read 0 until the
; latch is first written. This matches the VG-8020.
;
; In:  A = 0..19    Out: A = $00/$FF (sense/button) or 0..255 (X/Y)
; Changes: AF, BC, DE, HL
; Evidence: scratchpad/padtrace_probe.py.
gtpad:
                cp      8
                jr      c,gtpad_tp      ; 0..7 -> touch panel
                xor     a               ; 8..19: light pen / mouse -> not supported
                ret
gtpad_tp:
                ld      c,a
                and     3               ; sub-function 0..3
                ld      e,a
                ld      a,c
                rrca
                rrca
                and     1               ; device 0/1 -> selects the port
                ; Per port: B = R15 with the 8th terminal HIGH and the port selected
                ; for reading (b6), C = same with the 8th terminal LOW (the SCK/CS
                ; drive line).  device 0 -> port 1 (b6=0, drive b4); device 1 ->
                ; port 2 (b6=1, drive b5).
                ld      b,$BF           ; port 1 read select: b7=1 b6=0 b5=1 b4=1
                ld      c,$8D           ; port 1 frame: selected, SCK high, DI 0
                                        ; (the trace's own value)
                ld      hl,$0110        ; H = SCK (b0), L = /CS (b4); DI = SCK*2
                jr      z,gtpad_dev
                ld      b,$FF           ; port 2 read select: b7=1 b6=1 b5=1 b4=1
                ld      c,$C7           ; port 2 frame: selected, SCK high, DI 0
                ld      hl,$0420        ; H = SCK (b2), L = /CS (b5)
gtpad_dev:
                ; X (sub 1) and Y (sub 2) are pure latch reads -- no port I/O, no di.
                ld      a,e
                cp      1
                jr      z,gtpad_getx
                cp      2
                jr      z,gtpad_gety
                di                      ; sense / button touch the port
                or      a
                jr      z,gtpad_sense   ; sub 0
                ; sub 3: the pen SWITCH (terminal 4, R14 b3, active low)
                call    gtpad_selread   ; select the port, read R14
                and     %00001000
                ei
                ld      a,0
                ret     nz              ; high = not pressed -> $00
                dec     a               ; low  = pressed     -> $FF
                ret
gtpad_getx:
                ld      a,(PADX)        ; last contacted X (0 if never contacted)
                ret
gtpad_gety:
                ld      a,(PADY)        ; last contacted Y
                ret
gtpad_sense:
                call    gtpad_contact
                jr      nz,gtpad_sense_no
                push    bc              ; [C = the DI-0 frame value]
                call    gtpad_frame     ; discarded -- it selects X (DI 0)
                ld      a,h
                add     a,a             ; the DI bit is the SCK bit's neighbour
                or      c
                ld      c,a             ; DI 1
                call    gtpad_frame     ; A = X, and it selects Y
                ld      (PADX),a
                pop     bc              ; DI 0 again
                call    gtpad_frame     ; A = Y
                ld      (PADY),a
                ei
                ld      a,$FF           ; contacted -> $FF
                ret
gtpad_sense_no:
                ei
                xor     a               ; not contacted -> $00, latch left as-is
                ret

;--------------------------------
; gtpad_selread: select the port (B) and read R14 into A.  Changes: AF
gtpad_selread:
                ld      a,b
                call    psg_r15         ; R15 = B (select port, 8th terminal high)
                ld      a,14
                out     (PSG_REGS),a
                in      a,(PSG_STAT)
                ret

;--------------------------------
; gtpad_contact: Z set iff the selected panel is contacted (R14 b0 low). Changes: AF
gtpad_contact:
                call    gtpad_selread
                and     %00000001       ; terminal 1, active low
                ret                     ; Z = contacted

;--------------------------------
; gtpad_frame: one uPD7001 frame. In: C = the
; R15 value "selected, SCK high, DI as wanted", H = the port's SCK bit, L = its
; /CS bit. Out: A = the 8 bits read off SO (R14 b2), MSB first -- the conversion
; the PREVIOUS frame's DI selected. Changes: AF, DE   (B, C, H, L preserved)
gtpad_frame:
                ld      e,0             ; end-of-conversion wait, bounded: a JOYSTICK
gtpad_eoc:                              ; in the port holds terminal 2 (down) low
                ld      a,14            ; for as long as it is pushed
                out     (PSG_REGS),a
                in      a,(PSG_STAT)
                and     %00000010       ; R14 b1 = end of conversion
                jr      nz,gtpad_go
                dec     e
                jr      nz,gtpad_eoc
gtpad_go:
                ld      d,0             ; D = accumulated byte
                ld      e,8             ; 8 result bits
gtpad_cbit:
                ld      a,c
                call    psg_r15         ; selected, SCK high (DI held)
                ld      a,c
                xor     h
                call    psg_r15         ; SCK low
                ld      a,14
                out     (PSG_REGS),a
                in      a,(PSG_STAT)
                and     %00000100       ; SO = R14 b2 (terminal 3)
                sla     d               ; make room (MSB first); clobbers flags...
                or      a               ; ...so re-test the SO bit still in A
                jr      z,gtpad_cnext
                inc     d               ; SO high -> set this bit
gtpad_cnext:
                dec     e
                jr      nz,gtpad_cbit
                ld      a,c
                call    psg_r15         ; SCK high
                ld      a,c
                or      l
                call    psg_r15         ; deselect -- the conversion starts
                ld      a,d
                ret

tape_end:       ; marks the end of the routine block
; Guard: cassette routines must stay in the first 16K (page 0); a negative ds here
; means the code crossed $4000.
                ds      $4000 - tape_end
