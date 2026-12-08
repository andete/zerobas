; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
; Part of zerobas-disk, included by disk.asm (build with `pasmo -I disk`).
; Page-3 RAM templates and bodies: the console entries (conout_body, dirio_in_body,
; const_body, conin_line_body); the int_h_hiram template (the live $0038 handler) with
; the br_* bridge templates that share its RAM block; dos_handoff; install_dos_env;
; relocated FCB and file-size helpers; gdp_ext; the disk banner entry at $7F7C (k_7F7C).
; CLEAN-ROOM: every constant, address and algorithm here traces to a public source
; or a black-box oracle probe; nothing is derived from disassembly. See disk/PROVENANCE.md.

; --- shared page-0 main-ROM inter-slot helpers (CONOUT M8 + int_h A-2) ----------
; br_mainin_tmpl (below) saves the current $A8 to PG_SV_A8 and pages the main BIOS ROM into
; page 0. The main-ROM slot is read at runtime from EXPTBL[0] ($FCC1), the standard cell
; holding the slot id (bit7=expanded, [3:2]=subslot, [1:0]=primary). Sets page 0's primary to
; that primary and, if the slot is expanded, programs its page-0 subslot too. Only the page-0
; (and, transiently, page-3) $A8 fields move: page 1 (this ROM) keeps running and page 2 (the
; stack) survives, so call/ret is safe. Caller must be DI and pair it with pg0_mainrom_out.
; Clobbers A,B,C,D,E,H,L.
; CLEAN-ROOM: EXPTBL/$FCC1, SLTTBL/$FCC5, the $A8 primary register and the $FFFF
; secondary protocol are documented MSX BIOS ABI (MSX2 TH ch.2/2.4); no oracle bytes.
; On the CF-3300 EXPTBL[0]=$00 (unexpanded), so the primary path is exercised; the expanded
; sub-path is spec-derived and not reachable there.

; pg0_mainrom_out is in disk/fat.asm.

; --- conout_body - the real $5454 CONOUT (M8/8.67; char-reg fix M10/§8.80) ------
; Emit the char (in E) via the main-ROM CHPUT ($00A2). Reached from the $5454 veneer
; (jp conout_body). Pages the main ROM into page 0 (br_mainin_tmpl), calls CHPUT, restores
; (pg0_mainrom_out). DI spans the window; EI on exit.
;   in:  E = char ; out: A = char, BC/DE/HL/IX/IY preserved
; The char is read from E, not A: the relocated MSX-DOS kernel's per-char output loads E and
; leaves A=0, while the early MSXDOS.SYS sign-on passes it in both. E is the register common
; to both callers (black-box: the $7922-entry call sequence spells the sign-on text in E).
; CLEAN-ROOM: E=char is the MSX-DOS BDOS CONOUT (func 2) ABI convention; no oracle bytes.
;
; $5454 is also the canonical BDOS $06 DIRIO entry; the kernel routes both funcs here
; (tier2-m22-cpmver-spec.md §4.7/§6.3). C holds the function code only on calls routed
; through the kernel's common BDOS dispatch (return address $D88A); direct callers
; (COMMAND.COM's column-padding loop, the early $0320 sign-on) can leave anything in C. So the
; return address is peeked first, without disturbing the stack, and C is trusted only when it
; is $D88A; only then is E=$FF (the published DIRIO input convention) tested.
; The caller's AF is pushed first, before anything touches flags: callers rely on their entry
; flags surviving the call (the kernel path tests them for line-wrap bookkeeping).
conout_body:
                push    af                  ; preserve caller AF/flags before any check
                push    hl                  ; HL scratch for the return-address peek
                ld      hl, 4
                add     hl, sp              ; HL -> caller's return address (2 pushes = +4)
                ld      a, (hl)
                cp      $8A
                jr      nz, conout_not_dispatch
                inc     hl
                ld      a, (hl)
                cp      $D8
                jr      nz, conout_not_dispatch
                ; ret == $D88A: C holds the BDOS func code here (§4.7).
                ld      a, c
                cp      $06
                jr      nz, conout_not_dispatch
                ld      a, e
                inc     a                   ; E = $FF? (both continuations reload A)
                jp      nz, conout_dirio_out ; DIRIO OUTPUT: raw
                pop     hl                  ; restore caller's HL
                pop     af                  ; restore caller's AF for dirio_in_body
; --- dirio_in_body - the $5454/$06 DIRIO input direction (M22a) ------------------
; Non-blocking read: CHSNS ($009C); if a key is queued, CHGET ($009F) it (no echo, per the
; published DIRIO contract) and return A=char; else A=$00. B/C/D/E survive (§5.3); HL is
; overwritten by the kernel's own exit mirror regardless (§5.2).
; CLEAN-ROOM: published DIRIO contract (map.grauw.nl) + CHSNS ($009C, the same
; documented MSX BIOS class as CHGET/CHPUT already used here); no oracle bytes.
dirio_in_body:
                push    bc
                push    de
                push    hl
                di
                call    br_mainin_tmpl
                call    $009C               ; CHSNS: A=$00 empty / nonzero ready (BIOS ABI)
                or      a
                jr      z, dirioin_done     ; no key queued: A = 0 already
; innoe_body (disk/kernel-console.asm) jumps in here after its own entry.
dirio_chget:
                call    $009F               ; CHGET: A := char (no echo, DIRIO contract)
; the shared exit of the console bodies: page the BIOS back out, keep A.
dirioin_done:
                push    af                  ; stash result across mainrom_out (clobbers A)
                call    pg0_mainrom_out
                ei
                pop     af
                pop     hl
                pop     de
                pop     bc
                ret
; TAB expansion and the $F237 logical-column bookkeeping. The per-char emit
; (conout_emit_e) sits above the FDC window and is reached by absolute call.
; Contract: char in E, A := E.
conout_not_dispatch:
                pop     hl                  ; restore caller's HL; caller AF stays on the stack
                call    co_ctl              ; a pending ^C / ^S under MSX-DOS (disk/kernel.asm)
                ld      a, (PRN_ECHO)       ; Ctrl-P's printer echo: the char to the
                dec     a                   ; printer too. Only when exactly 1: under BASIC the cell keeps
                call    z, lstout_body      ; the RAM fill $FF. lstout_body keeps BC/DE/HL.
                ld      a, e                ; char arrives in E ($5454 CONOUT contract)
                cp      $09                 ; TAB? -> expand to the next 8-column stop
                jr      z, conout_tab
                call    conout_emit_e       ; CHPUT the char + $F237 column bookkeeping
                pop     af                  ; restore caller AF/flags (pushed at entry)
                ld      a, e                ; return A := E (the emitted char, §5.1)
                ret
; conout_tab ($09): emit spaces to the next 8-column stop (at least one). conout_emit_e does
; col++ per space and returns A = the new column, so the loop re-tests A & 7. The stop is the
; LOGICAL column ($F237), not the screen cursor (§5.3). Exits A=$00 as stock does (§8.1).
; do{ emit ' '; col++ }while(col&7).
conout_tab:
                push    de                  ; preserve caller DE (loop clobbers E with $20)
conout_tab_loop:
                ld      e, $20              ; a space
                call    conout_emit_e       ; CHPUT ' ' + col++ ; returns A = the new column
                and     $07                 ; stop at an 8-column boundary
                jr      nz, conout_tab_loop
                pop     de                  ; restore caller DE
                pop     af                  ; restore caller AF/flags (pushed at conout_body entry)
                ld      a, 0                ; exit A := $00 (stock's post-TAB value, §8.1)
                ret


; --- const_body - the $543C CONST canonical entry (M22a) -------------------------
; Non-blocking poll: CHSNS ($009C) -> A=$FF ready / A=$00 empty (the published CONST
; contract; CHSNS itself returns nonzero/zero, normalized to $FF/$00 here). B/C/D/E preserved.
; CLEAN-ROOM: published CONST contract (map.grauw.nl) + CHSNS; no oracle bytes.
const_body:
                push    bc
                push    de
                push    hl
                di
                call    br_mainin_tmpl
                call    $009C               ; CHSNS: A=$00 empty / nonzero ready (BIOS ABI)
                add     a, $FF              ; CF := (A != 0)
                sbc     a, a                ; MSX-DOS CONST contract: ready -> A=$FF, else $00
                jr      dirioin_done        ; dirio_in_body's exit


; --- cpmver_body - the $41EF CPMVER canonical entry (M22a) -----------------------
; A := $22 (the published CP/M-2.2-compatibility version constant, map.grauw.nl _CPMVER),
; B := 0. HL is overwritten by the kernel's own exit mirror regardless ($F306 stays set,
; §5.2). The body is in disk/pageenv.asm.
login_body:
                ld      a, (DRVCNT)         ; DRVCNT = $F347 = logical-drive count
                ld      b, a                ; B := DRVCNT (loop counter, temporarily)
                ld      hl, 1
                or      a
                jr      z, login_bits_done  ; DRVCNT=0 -> bitmap 0 (defensive)
login_shift:
                add     hl, hl
                djnz    login_shift
login_bits_done:
                dec     hl
                ld      a, l                ; A := (1<<DRVCNT)-1 (fits one byte for DRVCNT<8)
                ld      b, 0                ; B := 0 (LOGIN exit contract)
                ret

; --- stime_body - the $55E6 STIME canonical entry (M22a) -------------------------
; A := 0 (success); B := H (hours); C := L (minutes) -- the published STIME contract's
; minimal valid-input path (map.grauw.nl); D/E (seconds/hundredths) untouched, matching the
; pinned oracle (§5.1 r2). Range validation (A:=$FF on out-of-range input) is not
; implemented: stock's invalid path was never observed (§8.2). The body is in disk/kernel-date.asm.

; --- dskrst_body - the $509F DSKRST canonical entry (M22a) -----------------------
; Contract only (the body is no longer in this file): a tail-jump into the $50A9
; continuation stub, which gives the pinned A=0; (W50A9_WRKB):=0; DE=IX=$F1AA. HL is
; overwritten by the kernel's own exit mirror regardless, so the stub's HL is immaterial.
; Real flush semantics are unverifiable (no dirty buffers at these call sites): the register
; contract is the observable surface (§8.4).

; --- conin_line_body - the $50E0 CONIN line routine (M13; tier2-conin-spec.md v3) ---
; The documented BDOS func-$0A buffered-line read (tier2-conin-spec.md v3), written from the
; published CHGET ($009F) contract, the CONOUT veneer (echo) and the func-$0A buffer layout
; ([DE+0]=max/[DE+1]=count/[DE+2..]=chars). Reached from the $50E0 veneer
; (jp conin_line_body). No return register: the result lives in the buffer. One CHGET per
; char: CR ends the line, BS backs up one char (buffer edit only), else echo via
; conout_body and store. Under MSX-DOS the other control keys go to cinl_ctl
; (disk/kernel-dskfmt.asm): Ctrl-C / P / N / U / ESC / X / R act as the CF-3300's, a stored one
; echoes as ^E; under BASIC they are stored.
; CLEAN-ROOM: CHGET/CHPUT/func-$0A buffer are the published/cross-vendor BDOS ABI; the
; stock $50E0 routine's internals were never read (only its entry regs, black-box).
;   in:  DE = buffer base ; out: buffer filled (func-$0A layout); BC/DE/HL preserved
conin_line_body:
                push    bc
                push    hl
                ld      (CONIN_BUF), de     ; stash buffer base (pg0_mainrom_* clobbers D/E)
                ld      a, (de)
                ld      (CONIN_MAX), a      ; max length = buf[0]
                xor     a
                ld      (CONIN_COUNT), a    ; running fill count starts at 0
cinl_getchar:
                call    innoe_body          ; A = the key read
                cp      $0D                 ; CR -> line done
                jr      z, cinl_cr
                cp      $08                 ; BS -> edit back one char
                jr      z, cinl_bsp
                cp      $20                 ; the other control keys (disk/kernel-dskfmt.asm)
                jp      c, cinl_ctl
cinl_store:
                ld      c, a                ; C = the char to store/echo
                ld      hl, (CONIN_MAX)     ; L = max, H = fill count (CONIN_COUNT
                ld      a, l                ; = CONIN_MAX + 1): one word load
                cp      h
                jr      z, cinl_getchar     ; buffer full -> drop the char (no room)
                ld      de, (CONIN_BUF)
                inc     de
                inc     de                  ; DE -> buf[2 + count]
                ld      l, h
                ld      h, 0
                add     hl, de
                ld      (hl), c             ; store the char
                ld      hl, CONIN_COUNT
                inc     (hl)                ; count++
                ld      e, c                ; echo (E = char): conout_body, or ^E for a control
                call    cinl_echo           ; key under MSX-DOS
                jr      cinl_getchar
cinl_bsp:
                ld      hl, CONIN_COUNT
                ld      a, (hl)
                or      a
                jr      z, cinl_getchar     ; nothing to erase -> ignore
                dec     (hl)
                ; and un-echo it (BS, space, BS), as the CF-3300's BUFIN does.
                ; Evidence: scratchpad/XK_stock.out.
                ld      hl, cinl_bs
                call    fmt_pr
                jr      cinl_getchar
cinl_cr:
                ld      e, a                ; Return echoes CR: the CF-3300 leaves the
                call    conout_body         ; cursor at column 0 of the input line
cinl_done:
                ld      de, (CONIN_BUF)
                inc     de                  ; DE -> buf[1] = count
                ld      a, (CONIN_COUNT)
                ld      (de), a
                inc     de                  ; DE -> buf[2] (first char slot)
                ld      l, a
                ld      h, 0
                add     hl, de              ; HL -> buf[2 + count]
                ld      (hl), $0D           ; terminate with CR right after the last stored char (buf[2] if count=0): observed on
                                            ; stock's own buffer; COMMAND.COM's date-reply parser scans from buf[2]
                                            ; for it rather than trusting count (tier2-conin-spec.md §6)
                ld      a, (hl)             ; A = $0D, as both references answer BUFIN from $F37D (CONIN.md R-BC-BUFIN)
                pop     hl
                pop     bc
                ret

; --- int_h_body - REMOVED 2026-09-09 (D-INTHDEAD) ---------------------------------
; The old page-1 $0038 handler is gone; int_h_hiram_tmpl below is the live one and
; implements the contract measured from the stock machine: its $0038 handler saves registers
; and calls the main-ROM KEYINT inter-slot (disk/docs/provider-oracle-scope.md §8.70 O-2, a
; `pctrace --arm 0xDDAE --stock` reading). p0_env_tab (disk/kernel-basent.asm) vectors $0038 to
; INT_H_HIRAM, never to page 1.
;
; --- int_h_hiram_tmpl - the LIVE $0038 handler, A-3 + A-5 (tier2-a5-spec.md) ------
; Relocated by LDIR into INT_H_HIRAM ($DDAE, page-3 high RAM) during init, so it survives
; COMMAND.COM reclaiming page 1. Relocatable: straight-line, only a PC-relative jr and the
; fixed call $0038 (no template-relative call/jp); all data refs ($A8/$FFFF, EXPTBL/SLTTBL,
; PG_SV_A8, $0038) are absolute addresses. Pages the main ROM into page 0 only (page 1, the
; TPA, is never touched), calls the main-BIOS KEYINT, restores, EI, RET. BIOS-agnostic
; (EXPTBL[0]); the expanded-slot path is spec-derived (the CF-3300 is unexpanded).
; CLEAN-ROOM: our own code/address; $DDAE is an oracle WHERE, never stock's bytes.
;
; Runs on the interrupted code's stack (the standard MSX interrupt convention), not a private
; one: KEYINT needs ~60 B, unbounded via the H.TIMI/H.KEYI hooks, and overflowed a 48-byte
; private stack into the WA_SEG trampoline laid out just below it (tier2-a5-spec.md). Caller
; stacks here (kernel, COMMAND.COM) have ample room.
int_h_hiram_tmpl:
                push    af
                push    bc
                push    de
                push    hl
                di
                call    BR_MAININ           ; the main BIOS into page 0 (clobbers A..L)
                call    $0038               ; main-ROM KEYINT: ack + H.KEYI + H.TIMI + kb + JIFFY
                di                          ; close KEYINT's internal EI before un-mapping
                ld      a, (PG_SV_A8)       ; page 0: DOS's RAM again
                out     ($A8), a
                pop     hl
                pop     de
                pop     bc
                pop     af
                ei
                ret
; br_mainin / br_p0in -- the page-0 switch, in RAM: the main BIOS (br_mainin) or the slot in
; C (br_p0in, ENASLT's page-0 case) into page 0, the caller's $A8 kept in PG_SV_A8. Caller
; DI; clobbers A..L. The expanded path parks page 3 on the target's primary to reach its
; $FFFF, so from RAM it holds only when that primary IS page 3's (the RAM slot 3-0); an
; expanded BIOS slot elsewhere would unmap this code.
br_mainin_tmpl:
                ld      a, (EXPTBL)
                ld      c, a
br_p0in_tmpl:
                in      a, ($A8)
                ld      (PG_SV_A8), a       ; save full primary-slot config (restore key)
                ld      a, c
                and     $03                 ; A = the slot's primary
                ld      b, a
                ld      a, (PG_SV_A8)
                and     $FC                 ; clear page-0 primary field
                or      b
                out     ($A8), a            ; primary now in page 0 (pages 1/2/3 kept)
                bit     7, c                ; expanded?
                ret     z
                ld      a, c
                rrca
                rrca
                and     $03                 ; A = subslot S
                ld      e, a
                ld      hl, SLTTBL
                ld      a, b
                add     a, l                ; SLTTBL aligned, P<4 -> no page crossing
                ld      l, a                ; HL = &SLTTBL[P]
                ld      a, (hl)
                and     $FC                 ; clear page-0 subslot field
                or      e
                ld      (hl), a             ; update the SLTTBL[P] mirror
                ld      e, a                ; E = new secondary value for $FFFF
                ld      a, b
                rlca
                rlca
                rlca
                rlca
                rlca
                rlca                        ; P << 6
                ld      d, a
                ld      a, (PG_SV_A8)
                and     $3C                 ; keep pages 1/2 ; clear page-0 + page-3 fields
                or      b                   ; page-0 primary = P
                or      d                   ; page-3 primary = P (reach P's $FFFF expander)
                out     ($A8), a
                ld      a, e
                ld      ($FFFF), a          ; P's secondary: page-0 subslot = S
                ld      a, (PG_SV_A8)
                and     $FC                 ; restore page-3 (& 1/2) primaries; clear page 0
                or      b                   ; page-0 primary = P (now subslot S)
                out     ($A8), a
                ret
; br_back -- where a bridged main-BIOS entry returns (br_go's frame, or via the `jp` after
; BR_CFOP). The caller's $A8 rides on the stack, not in PG_SV_A8: a callee may page the BIOS
; in itself and reuse that cell. Only page 0 goes back (ENASLT's pages 1-2 stay as the BIOS
; set them); the interrupt state is the callee's, as the BIOS leaves it.
;   in: stack [saved $A8 in H][caller's return]
br_back_tmpl:
                ex      (sp), hl            ; H = the caller's $A8
                push    af                  ; the callee's answer
                ld      a, i                ; P/V = IFF2
                jp      pe, BR_BACK + (brb_iff - br_back_tmpl) ; the RAM copy (absolute)
                ld      a, i                ; a false 0 is possible, ask again
brb_iff:        push    af
                di
                ld      a, h
                and     $03
                ld      l, a                ; L = page 0's primary before the call
                in      a, ($A8)
                and     $FC
                or      l
                out     ($A8), a            ; page 0: DOS's RAM again
                ; ENASLT's A is the $A8 it set, and the BIOS set it with page 0 still the BIOS, so the
                ; caller would get $FC where the CF-3300 returns the final value ($FF with every page
                ; RAM; a disk's boot code reads it). The bridged entry is BR_TGT; RDSLT's and CALSLT's
                ; A are left alone. RDSLT and WRSLT likewise: their D is the $A8 at entry (and WRSLT's A
                ; too) -- the CF-3300 hands back the caller's, the bridge's BIOS call saw $FC.
                ; Evidence: scratchpad/sdsboot_ena_zb3.out.
                ld      l, a                ; L = the $A8 just written
                ld      a, (BR_TGT)
                cp      $24                 ; ENASLT: A
                jr      z, brb_a
                cp      $14                 ; WRSLT: D and A
                jr      z, brb_wr
                cp      $0C                 ; RDSLT: D
                jr      nz, brb_keep
                ld      d, l
                jr      brb_keep
brb_wr:
                ld      d, l
brb_a:
                ld      a, l
                ld      hl, 3
                add     hl, sp              ; [IFF af][callee af]: +3 = the callee's A
                ld      (hl), a
brb_keep:
                pop     af
                jp      po, BR_BACK_DI      ; interrupts were off: leave them off
                pop     af
                pop     hl
                ei
                ret
br_back_di_tmpl:
                pop     af
                pop     hl
                ret
int_h_hiram_end:

; --- dos_handoff — DOS-only $F338 default + the step-7 "load the system" call ---
; COMMAND.COM's startup branches on $F338 (observed: a read at PC $C26B): 0 = "no AUTOEXEC
; -> prompt", nonzero -> the wrong path (SELDSK/loop). Stock's disk ROM clears $F338 at boot,
; so it is defaulted to 0 just before the boot sector's step-7 entry. $F338 is dual-purpose
; (a $C9 RET BASIC hook stub on C-BIOS, $00 for DOS), so the host value is SAVED and
; RESTORED if the call returns, which only a non-system / data disk does (a real DOS disk JPs
; into MSXDOS.SYS and never returns, so the 0 persists to COMMAND.COM's read; the push is
; abandoned, MSXDOS.SYS resets SP). Called from boot_sig_ok with IX=$F195 and the page-0 env
; laid. (tier2-f338-default-spec.md)
; Also defaults the date-format cells $F30D=01 / $F30E=00 (as stock's disk ROM, observed
; black-box): COMMAND.COM reads $F30E at PC $CDA7 to format the boot date, and left $FF the
; date prints malformed and the prompt loops. (tier2-gdate-spec.md)
; Also zeroes the printer-echo cell $F23B: the main-BIOS RAM scan leaves it $FF, and
; COMMAND.COM's DIR line-end code then treats it as "a list device is attached" and echoes
; each line's CR/LF through BDOS $05 LSTOUT (2 extra calls per file). Stock zeroes it once in
; this boot phase (black-box write at $57BE, disk/docs/tier2-m27-lstout-spec.md);
; COMMAND.COM's own save/restore keeps it 0 afterwards.
; Both entries mark BASENT_REQ for the duration; a disk that returns puts the old value back.
; CALL SYSTEM (hk_system, kernel-basent.asm) enters at dos_handoff_keep: the CF-3300 returns
; to MSX-DOS without clearing the screen. The mark is DOS_TRY, not DOS_SIG: a boot code that
; cannot open MSXDOS.SYS jumps to $4022 from INSIDE this call, and $4022 must tell that apart
; from MSX-DOS's own `BASIC`. DOS_SIG is set when MSX-DOS really starts: MSXDOS.SYS calls
; $50A9 (w50a9_stub, kernel.asm), which no failing boot code does.
; Evidence: scratchpad/bootdate_run.out, scratchpad/callsystem_warm.out.
dos_handoff:
                call    dos_clear_screen    ; blank BASIC banner + home cursor (below)
dos_handoff_keep:
                ld      hl, (BASENT_REQ)    ; the mark, saved ...
                push    hl
                ld      hl, DOS_TRY         ; ... and set: a boot code is being run
                ld      (BASENT_REQ), hl    ; ($50A9 makes it DOS_SIG)
                ld      a, ($F338)          ; save host $F338 (BASIC hook stub on C-BIOS)
                push    af
                ld      hl, ($F30D)         ; save host $F30D/$F30E (date-format config)
                push    hl
                ld      a, ($F23B)          ; save host $F23B (printer-echo state)
                push    af
                xor     a
                ld      ($F338), a          ; DOS default: $F338 = 0
                ld      ($F23B), a          ; DOS default: $F23B = 0 (no printer echo)
                ld      ($F237), a          ; DOS default: $F237 = 0 (logical console column;
                                            ;   seeded before any output so TAB expansion starts
                                            ;   clean; DOS-console scratch, no host save/restore)
                ld      hl, $0001
                ld      ($F30D), hl         ; DOS default: $F30D=01, $F30E=00 (date format)
                ld      de, $F368           ; the boot code is entered with
                ld      hl, $F323           ; DE = $F368, HL = $F323, as on the CF-3300
                scf                         ; Cy = 1 -> step-7 "load the system" entry
                ; the boot sector's step-7 call, as at hsy_boot
                ; z80flow: targets external reads=DE,HL,F
                call    BOOT_ENTRY          ; DOS disk JPs into MSXDOS.SYS (no return)
                pop     af                  ; data disk returned: recover host $F23B
                ld      ($F23B), a
                pop     hl                  ; recover host values
                ld      ($F30D), hl
                pop     af                  ; recover host $F338
                ld      ($F338), a          ; restore the dual-purpose stub for BASIC
                jp      bt_req              ; the disk did not boot: the mark as it
                                            ; was before (disk/kernel-date.asm)


; FDC window $7F80-$7FBF: the National WD2793 registers ($7FB8-$7FBF, equates.inc) are
; memory-mapped and mirrored x8 across the whole window, so NOTHING -- executable or data
; read through the page -- may land there: it reads back as register values. The window is
; dead $00 pad, and the IF guard below turns code growing into it into a loud build error (a
; bare negative `ds` only warns).
; frl_cache -- a random channel's chain walk starts where the last one ended, as an MSX-DOS
; FCB keeps it: +28..29 the last cluster accessed, +30..31 its index in the chain (the
; kernel's BDOS seek, ws_cid, uses the same two fields; dout_open zeroes them, and cluster 0
; is never a data cluster, so 0 = no cache). Saves frnd_locate (disk/kernel.asm) walking from
; the file's first cluster on every PUT / GET.
; In: GP_CLIDX = the record's cluster index. Out: Z + HL = the cluster to walk from,
; GP_CLIDX = the steps left (a hit: the record at or past the cached index); NZ = walk from
; the first cluster. +28..29 is zeroed either way and only frl_done sets it again, so a walk
; that fails leaves no stale cache.
; Evidence: scratchpad/fdcput128_zb.out.
frl_cache:
                ld      c, (ix+30)
                ld      b, (ix+31)          ; BC = the cached index
                ld      e, (ix+28)
                ld      d, (ix+29)          ; DE = the cached cluster
                xor     a                   ; through A (`ld a,d` below reloads it)
                ld      (ix+28), a
                ld      (ix+29), a
                ld      hl, (GP_CLIDX)
                call    set_c30
                ld      a, d
                or      e
                jr      z, frc_miss         ; nothing cached
                sbc     hl, bc              ; (CF = 0) the steps from the cache
                jr      c, frc_miss         ; the record lies before it
                ld      (GP_CLIDX), hl
                ex      de, hl              ; HL = the cached cluster
                xor     a                   ; Z: a hit
                ret
frc_miss:
                or      1                   ; NZ: from the first cluster
                ret
; fcb_size_keep -- FCB (IX) +16..19 := BDOS_WRBYTES, the file's size so far. Clobbers HL.
fcb_size_keep:
                ld      hl, (BDOS_WRBYTES)
                ld      (ix+16), l
                ld      (ix+17), h
                ld      hl, (BDOS_WRBYTES + 2)
                ld      (ix+18), l
                ld      (ix+19), h
                ret
; frnd_pass_len -- BC := min(GP_LEFT, 512 - GP_WITHIN), and GP_LEFT -= BC: the bytes of the
; record that fit in the sector this pass holds. Clobbers A, DE, HL. GP_WITHIN is 0..511, so
; 512 - WITHIN cannot borrow; one store tail serves both arms (n into DE, GP_LEFT := 0).
frnd_pass_len:
                ld      hl, 512
                ld      de, (GP_WITHIN)
                or      a
                sbc     hl, de              ; HL = room in the sector (1..512); CF = 0
                ex      de, hl
                ld      hl, (GP_LEFT)
                sbc     hl, de              ; left - room
                jr      nc, fpl_split       ; left >= room: this pass takes the room
                add     hl, de              ; the rest fits: n = left, none over
                ex      de, hl              ; DE = n
                ld      hl, 0               ; GP_LEFT := 0
fpl_split:
                ld      (GP_LEFT), hl
                ld      b, d
                ld      c, e
                ld      hl, (GP_WITHIN)
                jp      fre_mbuf            ; HL += FAT_MBUF (disk/fat.asm)
; wrseq_wr_writeback -- the FCB (IX) after a WRITTEN sequential record (wrseq_body calls this
; only on A=$00; spec-diskbasic-option-closure.md item 5). Fully register-transparent:
; preserves AF/BC/DE/HL so wrseq_body returns bdos_seqwrite's exact registers (the kernel
; mirrors H := B, L := A). Everything comes from this FCB and this call alone, not from a
; counter shared by all FCBs and both directions:
;   +32 CR / +12 EX   := R + 1, R = this FCB's own EX * 128 + CR (fcb_rec / fcb_setrec)
;   +20..23, +24      := fcb_mark_written (BDOSX8)
;   +16..19           := BDOS_WRBYTES, the size so far (FMAKE zeroed it; stock keeps it)
;   +26/27            := BDOS_WRFIRST (bsw_first sets it on the first record)
;   +28/29, +30/31    := BDOS_WRCLUS, the cluster just written, and ITS index in the chain:
;                        WRBLK_CURSEC = n, the sector swr_pos placed the record in, through
;                        wfk_cache (spc_div(n)), so a later RDBLK / WRBLK walks from the
;                        right base through ci_cache.
wrseq_wr_writeback:
                push    af
                push    bc
                push    de
                push    hl
                call    fcb_rec
                inc     hl
                call    fcb_setrec          ; CR / EX := R + 1
                push    ix
                pop     hl
                call    fcb_mark_written    ; +20..23 date/time, +24's 40h cleared (BDOSX8)
                call    fcb_size_keep       ; +16..19
                ld      hl, (BDOS_WRFIRST)
                call    set_hl_first
                ld      hl, (BDOS_WRCLUS)
                ld      (FAT_CURCLUS), hl   ; wfk_cache's source: the cluster just written
                call    wfk_cache           ; +28/29 := it, +30/31 := spc_div(WRBLK_CURSEC)
wfk_pops:                                   ; (the disk banner's exit too)
                pop     hl
                pop     de
                pop     bc
                pop     af
                ret
; install_dos_env -- at every DOS entry (lay_page0_env), on every host: page 0 zeroed, the
; $0038 handler and the slot bridges to INT_H_HIRAM (three pieces, end to end), the $F368
; hook bodies to WA_SEG, and $F368 / $F368+3 pointed at them. Built here and not at init:
; WA_SEG and INT_H_HIRAM are BASIC's RAM until MSX-DOS starts.
install_dos_env:
                ld      hl, $0000           ; page 0 zeroed first
                ld      de, $0001
                ld      bc, $003F
                ld      (hl), l
                ldir
                ld      hl, int_h_hiram_tmpl
                ld      de, INT_H_HIRAM
                ld      bc, int_h_hiram_end - int_h_hiram_tmpl
                ldir
                ld      hl, br1_tmpl
                ld      bc, br1_end - br1_tmpl
                ldir
                ld      hl, br2_tmpl
                ld      bc, br2_end - br2_tmpl
                ldir
                ld      a, $C3
                ld      (WA_JMPTAB), a
                ld      (WA_JMPTAB + 3), a
                ; Page 0 is zero (the fill above) before the RST vectors go in, as on the CF-3300 at the
                ; boot code's entry ($0000-$003F: vectors at $000C/$0014/$001C/$0024/$0030/$0038 only,
                ; every other byte 0; read black-box). The CF-3300's `jp 0` NOP-slides through the zeros,
                ; and CALCULUS reads $0006 as its TPA top (0 there; "Not enough TPA-memory" otherwise).
                ; CLEAN-ROOM: page-0 RAM read as RAM on the CF-3300; own code.
                ; Evidence: scratchpad/AE_bootp0_page0.out.
                ld      hl, WA_SEG_ROM
                ld      (WA_JMPTAB + 1), hl
                ld      hl, WA_SEG_RAM
                ld      (WA_JMPTAB + 4), hl
                ld      hl, wa_seg_rom_tmpl ; ... and the hook bodies right after br2
                ld      bc, wa_seg_end_tmpl - wa_seg_rom_tmpl   ; (DE runs on: = WA_SEG)
                ldir
                ld      hl, br5_tmpl        ; ... then br5
                ld      bc, br5_end - br5_tmpl
                ldir
                jp      wa_patch            ; the hook bodies' subslots, then br6
; ldir_11 -- LDIR of 11 bytes.
ldir_11:
                ld      bc,11
                ldir                        ; +0: the source pattern
                ret
; dta_from_dos -- BDOS_DTA := DOS_DTAPTR.
dta_from_dos:
                ld      hl, (DOS_DTAPTR)
                ld      (BDOS_DTA), hl
                ret
; boot_rd -- read drive A's boot sector (sector 0) to BOOT_LOAD ($C000) and test its
; signature. Out: CF = the read failed; else Z = $EB or $E9 (A = that byte, NC), NZ / NC = not
; a boot sector. Clobbers BC, DE, HL as DSKIO does.
boot_rd:
                xor     a               ; drive A, Cy = 0 -> read
                ld      b, 1            ; one sector
                ld      c, a            ; media byte (ignored, single-drive)
                ld      d, a
                ld      e, a            ; logical sector 0 (the boot sector)
                ld      hl, BOOT_LOAD   ; -> $C000 (page-3 RAM)
                call    dskio
                ret     c
                ld      a, (BOOT_LOAD)  ; first byte = boot signature?
                cp      $EB
                ret     z
                cp      $E9
                ret     z
                or      $FF             ; neither: NZ, NC
                ret
; ce_col -- conout_emit_e's logical column ($F237) after the char in CONOUT_CHAR, the
; CF-3300's rule (black-box, BDOSXL): printable +1; CR, FF and HOME ($0B) -> 0; BS,
; cursor-left ($1D) and DEL ($7F) -1 (also at 0: $FF, as the CF-3300); every other control
; code (LF, BEL, ESC ...) leaves it. DIRIO's output does not count at all (conout_dirio_out,
; disk/kernel.asm).
; CLEAN-ROOM: the published column cell and black-box readings (BDOSXL's ($F237) per case).
; Entered by conout_emit_e's JP, with its BC / DE / HL on the stack: it pops them and returns
; for it. Out: A = the column.
; Out: A = the column.
; Evidence: scratchpad/XL2_stock.out.
ce_col:
                ld      hl, $F237
                ld      a, (CONOUT_CHAR)
                cp      $7F
                jr      z, cec_dec          ; DEL: -1
                cp      $20
                jr      nc, cec_inc         ; printable: +1
                cp      $08
                jr      z, cec_dec          ; BS
                sub     $0B
                cp      3
                jr      c, cec_zero         ; HOME, FF, CR ($0B .. $0D; below $0B wraps high)
                cp      $1D - $0B
                jr      nz, cec_done        ; other control codes: unchanged
cec_dec:        dec     (hl)                ; BS, cursor-left, DEL
                jr      cec_done
cec_inc:        inc     (hl)
                jr      cec_done
cec_zero:       ld      (hl), 0
cec_done:       ld      a, (hl)
                pop     hl                  ; conout_emit_e's
                pop     de
                pop     bc
                ret
; wrblk_size_max -- BDOS_WRBYTES(32) := max(FAT_FILESIZE, WRBLK_MULACC): a 32-bit unsigned
; compare (MSB byte first); copies the winner into BDOS_WRBYTES.
wrblk_size_max:
                call    mulacc_cmp
                ld      hl, WRBLK_MULACC
                jr      nc, to_wrbytes      ; MULACC >= FILESIZE: the new size
                ld      hl, FAT_FILESIZE    ; MULACC < FILESIZE: the old size wins
; to_wrbytes -- BDOS_WRBYTES := the 4 bytes at HL; copy4 -- (DE) := the 4 bytes at HL.
; Clobber BC; HL / DE end past the copy.
to_wrbytes:
                ld      de, BDOS_WRBYTES
copy4:
                ld      bc, 4
                ldir
                ret
; dc_unk -- dskchg_body's reading answer (docs/disk/DSKCHG.md R-DC-READ): the DPB at HL
; brought up to date (getdpb reads the boot sector; DE = the entry HL + 19, dpb_copy's ldir),
; then A = the disk's media byte, C as entered, and B $FF -- CHANGED -- when that media byte
; differs from C, else B 0 (both references, the VG-8020 + NMS 1200 and the CF-3300, answer
; B $FF for C $F8 on the $F9 disk). An unreadable disk: getdpb's Cy / A, B 0. (HL: the DPB's
; media cell; the references' HL is a working value of their own.)
; Evidence: scratchpad/XDENT3_run1.out.
dc_unk:
                push    bc
                call    getdpb
                pop     bc                  ; C = the entry's
                ld      b, 0
                ret     c
                ld      hl, -18
                add     hl, de              ; HL = the entry HL + 1: the DPB's media byte
                ld      a, (hl)
                cp      c
                ret     z                   ; the same: B 0, unknown (Z: Cy = 0)
                dec     b                   ; B $FF, changed
                or      a                   ; Cy = 0 (a media byte is never 0)
                ret
; fmt_key_nl -- DSKFMT's "strike a key" wait, then CR LF.
fmt_key_nl:
                call    fmt_key
                jp      dsb_nl              ; CR LF
; gdp_ext -- the $4016 GETDPB entry: getdpb with DSK_STAMP kept (a GETDPB does not restart
; DSKCHG's count on either reference; getdpb's boot-sector read stamps it via fdc_prep).
; Every register and flag getdpb returns is returned (ex (sp) / ld / pop keep F).
gdp_ext:
                push    hl
                ld      hl, (DSK_STAMP)
                ex      (sp), hl            ; [the stamp], HL = the caller's
                call    getdpb
                ex      (sp), hl            ; HL = the stamp, [getdpb's HL]
                ld      (DSK_STAMP), hl
                pop     hl
                ret
; p1_sel -- install_p1blit's choice of P1_BLIT body. p1_blit_tmpl maps page 1 to RAM through
; the expander at $FFFF, which is page 3's: right only when this ROM's primary slot IS the
; RAM's (3-1 / 3-0). As a cartridge in a non-expanded slot, page 1 would stay this ROM and
; the LDIR would write into it. At install page 1 is this ROM and page 3 the RAM, so port $A8
; says which: the same primary -> the expander body; another -> p1n_tmpl, which switches
; page 1's PRIMARY slot to page 3's (the RAM's subslot there left as the host has it: under
; MSX-DOS the TPA's). CLEAN-ROOM: port $A8 is the i8255 PPI primary-slot register (MSX2 TH
; ch.2); own code.
;   out: Z, HL = p1_blit_tmpl -- or NZ, HL = p1n_tmpl, A = page 1's primary bits XOR page 3's   clobbers B
; Evidence: scratchpad/AE_p1ne_ext.out.
p1_sel:
                in      a, ($A8)
                ld      b, a
                rrca
                rrca
                rrca
                rrca
                xor     b
                and     $0C                 ; page 3's primary XOR page 1's, in page 1's bits
                ld      hl, p1_blit_tmpl
                ret     z                   ; the same primary: the expander body
                ld      hl, p1n_tmpl
                ret
; wa_patch -- install_dos_env's tail: the $F368 / $F36B bodies' page-1 bits := our subslot / the RAM's
wa_patch:
                ld      a, (HOOK_SLOT)
                and     $0C
                ld      (WA_SEG_ROM + (wsr_ld - wa_seg_rom_tmpl) + 1), a
                call    ram_p1bits
                ld      (WA_SEG_RAM + (wsm_ld - wa_seg_ram_tmpl) + 1), a
                                            ; ... and br6
; install_br6: install_dos_env's last piece: br6, the page-1/2 CALSLT, LDIR'd on from where br5
; ended (DE runs on).
install_br6:
                ld      hl, br6_tmpl
                ld      bc, br6_end - br6_tmpl
                ldir
                ret
; dskio_bump: FDC_DEST := HL; FDC_LSEC += 1; FDC_CNT -= 1, the per-sector advance for both
; directions. Both read arms must store the destination: the page-1 arm's FDC_DEST is
; SECTOR_BUF until this puts the real one back.
dskio_bump:
                ld      (FDC_DEST), hl
                ld      hl, (FDC_LSEC)
                inc     hl
                ld      (FDC_LSEC), hl
                ld      a, (FDC_CNT)
                dec     a
                ld      (FDC_CNT), a
                ret
; hkd_num -- FRMEVL ($4C64, hkd_frm in disk/driver.asm) at HL, the value as an integer in DE; HL past the expression.
hkd_num:
                call    hkd_frm             ; (falls into fb_int)
; fb_int -- FRMEVL's number in DAC (VALTYP 2: DAC+2; 4 / 8: BCD, the reference's shape on
; both BASICs) as an integer in DE, truncated toward zero; a string Type mismatch, a float of 5+ digits Overflow.
; HL kept. Clobbers A, BC.
fb_int:
                ld      a, (FACTYP)
                cp      3
                ld      de, (FAC + 2)
                ret     c                   ; VALTYP 2: the integer
                ld      a, 13               ; (flags kept) a string: Type mismatch
                jp      z, fbi_raise
                push    hl
                ld      de, FAC
                ld      a, (de)
                ld      b, a                ; B = sign / exponent (excess 64)
                and     $7F
                ld      hl, 0
                sub     $41                 ; the integer digits - 1; CF: below 1
                jr      c, fbi_sign
                cp      4
                jp      nc, fbi_ovf         ; 5 digits or more: Overflow (an unmeasured edge -- an integer constant
                                            ; or variable comes as VALTYP 2, unbounded by this)
                inc     a
                ld      c, a                ; C = the integer digits, 1..4
fbi_lp:         inc     de                  ; DE -> the next two digits
                ld      a, (de)
                rrca
                rrca
                rrca
                rrca
                call    fbi_add             ; the high digit
                dec     c
                jr      z, fbi_sign
                ld      a, (de)
                call    fbi_add             ; the low digit
                dec     c
                jr      nz, fbi_lp
fbi_sign:
                bit     7, b
                jr      z, fbi_pos
                xor     a
                sub     l
                ld      l, a
                sbc     a, a
                sub     h
                ld      h, a                ; HL = -HL
fbi_pos:
                ex      de, hl              ; DE = the value
                pop     hl
                ret
; hk_frnd -- OPEN "f" AS #n (no FOR clause: RANDOM) -- H_FOPEN, FOPEN_SEL_RAND.
; FCH_ACTIVE is the channel being opened (OPEN stores it), DISK_FCB_NAME the parsed 8.3 name.
; LOC := 0 (the CF-3300 reads 0 before any GET / PUT: dout_open's zeroed +33..35), find the
; file -- or create it (no truncation: RANDOM keeps an existing file). The record (block+9)
; is NOT touched or space-filled: the CF-3300 never does (a fielded B$ still reads its old
; bytes after CLOSE and a re-OPEN, a FRESH block reads whatever RAM held), so a PUT before
; any LSET writes those bytes, as the reference does.
; hk_fmake's tail: status 0 open; 1 with the code pending.
; Evidence: scratchpad/flddesc_run.out, scratchpad/fldfresh_run.out.
hk_frnd:
                call    hk_openfind         ; IX = the row; FAT_FIRSTCLUS / ... / the entry
                jp      c, hfm_create       ; hk_fmake's create, byte for byte (a new, empty
                                            ; entry -- dout_open zeroed the first cluster and the size)
                call    set_first           ; the row's first cluster
hfr_size:
                call    hfr_copy
                jp      hfm_ok              ; the entry's place, LOF, status 0
co_c:           cp      $03
                jp      nz, co_out          ; any other key: left in the buffer
                call    innoe_body          ; take the ^C
co_brk:                                     ; `^C`, then the warm boot -- the line input's ^C
cc_break:       ld      hl, cc_ctlc
                call    fmt_pr
                jp      $0000               ; the warm boot: COMMAND.COM's A> again, as bdos_dskio's
                                            ; Abort. (Entering the handler BREAKV names, $D76D, from
                                            ; inside the call hung after the ^C.)
                ds      $7F7C - $, $00
; zerobas's banner entry, outside the standard $4010-$4033 disk-ROM table (that slot, $4022,
; is BASENT). Main CALSLTs it (basic/interp.asm, `ld ix,$7F7C`).
k_7F7C:         jp      disk_show_banner    ; $7F7C: emit "zerobas Disk BASIC"
                IF ($ > $7F80)
                ENDIF
                ds      $7FC0 - $, $00      ; skip OVER the dead $7F80-$7FBF FDC window
; fw_done -- fren_wild's end (disk/kernel.asm): [idx][cnt] and the frame dropped; A =
; $FF when nothing was renamed, else 0.
fw_done:                                    ; Z = nothing renamed (fw_end's `or`)
                ld      hl, 12
                add     hl, sp              ; (keeps Z)
                ld      sp, hl              ; the frame dropped
                jp      z, fren_miss        ; nothing matched: $FF
fw_hl0:                                     ; (fdel_ok's and wrrnd_zero's exit too)
                call     clr_f306   ; dispatcher-flag rule
                ld      h, a
                ld      l, a                ; HL = 0, as the CF-3300 leaves it (BDOSX3 rec 14)
                ret
                ds      $7FD1 - $, $00
; conout_body's stub + conout_tab (below the window) reach conout_emit_e by absolute call.
; The `ds` above pins it at $7FD1, above the window top $7FBF, so its own instruction fetches
; never read FDC registers; the IF guard below fires loudly if it would start in or below the
; window. Spec: tier2-m22b-slice2-reloc-spec.md.
                IF ($ <= $7FBF)
CONOUT_EMIT_IN_HOLE: equ conout_emit_e_would_start_in_or_below_the_FDC_register_window
                ENDIF
; conout_emit_e -- CHPUT the char in E via the inter-slot window above, then maintain the
; logical column at $F237 (ce_col). The column work runs INSIDE this routine's HL push/pop
; guard, so conout_body keeps its BC/DE/HL/IX/IY-preserved contract (the kernel console loop
; holds its string pointer in HL). $F237 is a page-1 kernel-ABI DATA cell shared across every
; output path (func-2/func-9/BUFIN-echo, §5.5), addressed by its literal address.
; CLEAN-ROOM: the do-while tab rule + column semantics are derived from OUR OWN injected
; TABTEST files' observable output + the published _CONOUT contract; no stock bytes decoded.
;   in: E=char ; out: A = the UPDATED $F237 column (NOT the char -- the TAB loop tests
;   A & 7; conout_body's normal path reloads the char via `ld a,e`); BC/DE/HL/IX/IY preserved.
conout_emit_e:
                ld      a, e                ; char arrives in E ($5454 CONOUT contract)
                ld      (CONOUT_CHAR), a    ; stash the char (A is needed for slot work)
                push    bc
                push    de
                push    hl
                di                          ; no interrupt while the BIOS is half-mapped
                call    br_mainin_tmpl
                ld      a, (CONOUT_CHAR)
                call    $00A2               ; CHPUT - emit A; preserves all registers
                call    pg0_mainrom_out     ; restore page 0
                ei
                jp      ce_col              ; the column rule (ce_col) and this routine's exit: A := the
                                            ; updated column. A JP, not a call: no deeper on the stack than
                                            ; before -- a `call` here (2 B more) broke calculus.dsk's boot loader

; --- pad to a full 16 KB page ($4000-$7FFF) --------------------------------
; f0_fill -- FCB #0 (dout_slot0) for the file a LOAD / SAVE-family statement just found or
; made, as the CF-3300 fills it in every one of them (SAVE, SAVE ,A, LOAD, ASCII LOAD, MERGE,
; BSAVE, BLOAD; black-box): dop_fill's drive / name / zeros / RS = 1, and +25 the root index
; of the entry fat_find / fat_dir_create left in FWR_DIRSEC / DIROFF (dout_dirpos). Every
; register kept but AF.
; Evidence: scratchpad/AE_bfiles_kind2.out, scratchpad/AE_concol_diskcorpus.out.
f0_fill:
                push    ix
                push    hl
                push    de
                push    bc
                call    dout_slot0
                push    hl
                pop     ix                  ; IX = FCB #0
                call    dop_fill
                call    dout_dirpos         ; +25
                pop     bc
                pop     de
                pop     hl
                pop     ix
                ret
                ds      $8000 - $, $00
