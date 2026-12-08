; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; cal-refill-body.inc — cal_refill shared body (TAPION-relock + slurp one
; 256-byte tape block into the buffer at CAS_BUFP).
;
; docs/spec-eviction-g5-space.md. Included only by sub/casmatch.asm (sub-ROM
; page 1), whose casmatch_tenant and casget_tenant hold every caller:
; cas_skip_data's csd_ascii arm, cal_getbyte's serve/read-ahead body (cal_serve)
; and cas_ascii_setup. basic/cload.asm has stubs for cal_getbyte and
; cas_ascii_setup that go into the casget tenant.
;
; Clean-room: our own code (see basic/cload.asm's header for the cassette
; file-format provenance).

; --- cal_refill: TAPION-relock + slurp one 256-byte tape block into the buffer
; at CAS_BUFP --------------------------------------------------------------------
; TAPION then a tight TAPIN*256 loop that keeps its position in CAL_CNT (RAM):
; nothing on the stack across TAPIN (requirement 1 in the cas_ascii_load header),
; and no gap between the lock and the first read (requirement 2). The target,
; (CAS_BUFP) + CAL_CNT, is re-read from RAM each byte: TAPIN clobbers every
; register. Out: CAL_CNT = 0 (wrapped after 256), so the buffer serves from
; position 0. TAPION failure (no such block) or a TAPIN short-read (corrupt or
; truncated tape) -> CF set = EOF.
cal_refill:
                call    TAPION              ; (re-)lock onto the block's leader
                ret     c                   ; no block -> EOF
                xor     a
                ld      (CAL_CNT),a         ; fill from position 0
cal_fill_lp:
                call    TAPIN               ; clobbers all; position is in CAL_CNT (RAM)
                jr      c,cal_fill_fail     ; short block / read fail -> EOF
                ld      c,a                 ; C = the byte
                ld      a,(CAL_CNT)
                ld      e,a
                ld      d,0
                ld      hl,(CAS_BUFP)       ; the channel's buffer
                add     hl,de               ; HL = buffer + pos
                ld      (hl),c
                inc     a
                ld      (CAL_CNT),a         ; pos++ (255 -> 0 ends the 256-byte block)
                jr      nz,cal_fill_lp
                ; The motor stops after every block. Left running, the tape plays
                ; on while ascii_read_lines tokenises, and a block whose lines take
                ; longer to tokenise than the next leader lasts is lost (a 21-line,
                ; 4-block program kept 360 of 631 bytes;
                ; probes/basic/basic_probe_cas_ascii.py, assertion 4). Stopped, the
                ; tape waits: the next refill's TAPION turns the motor on and
                ; relocks on the next block's own leader, which is what the
                ; per-block leaders of the ASCII format are for. openMSX's
                ; cassette player honours the motor line.
                call    TAPIOF              ; motor off (and EI)
                or      a                   ; CF clear; buffer full, CAL_CNT = 0
                ret
cal_fill_fail:
                scf                         ; truncated block -> EOF
                ret
