"""D-FOREIGNBASIC slice B: DSKI$ / DSKO$ on MS-BASIC's hook convention, one handler set for both BASICs.
Anchored on text; refuses on a missing or non-unique anchor."""
import sys

def rd(p):
    return open(p).read()

def sub1(s, a, b, f):
    n = s.count(a)
    if n != 1:
        sys.exit(f"REFUSE {f}: anchor x{n}: {a[:80]!r}")
    return s.replace(a, b)

# ---------------- disk/kernel.asm ----------------
K = "disk/kernel.asm"
k = rd(K)
start_m = "; --- hk_dsk: DSKI$ / DSKO$'s sector I/O in the disk ROM (MSX2 TH hooks H.DSKI / H.DSKO) ---\n"
end_m = "                jp      hka_st          ; DISKOP_STATUS := A, claimed (2026-12-03, 2 B)\n"
if k.count(start_m) != 1 or k.count(end_m) != 1:
    sys.exit("REFUSE kernel: hk_dsk bounds")
a, b = k.index(start_m), k.index(end_m) + len(end_m)
new_dsk = """; --- hk_dski / hk_dsko: DSKI$ / DSKO$ on MS-BASIC's hooks (H.DSKI / H.DSKO), one handler set for both BASICs ---
; 🏗️ D-FOREIGNBASIC slice B (2026-12-04). Measured on the VG-8020 (scratchpad/AE_sliceB_hooks.out, _hooks2.out):
; H.DSKO is a STATEMENT hook -- HL / A are CHRGTR's state past DSKO$ (HL = $46E6 after a number constant: only
; BASIC's own CHRGTR / FRMEVL go on from there, so the arguments are read through FRMEVL, never by hand) -- and it
; leaves by NEWSTT (fb_stmt_end). H.DSKI fires AT the DSKI$ token, before BASIC reads anything (HL = the token,
; whatever the arguments): the handler reads `(d,s)` itself and leaves as a function with HL past `)`, the value ""
; (DAC+2 -> a length-0 descriptor in DAC itself, VALTYP 3). zerobas's main calls both the same way
; (basic/str-engine.asm ex_dsko, basic/strvar.asm str_dski). The sector moves between (DSKBUF_PTR) and the disk with
; this ROM's own DSKIO; a failure raises the mapped code (DISKOP_ERR). Errors as measured on the VG-8020 + NMS 1200,
; the CF-3300 and zerobas (scratchpad/AE_step2_basic.out): `DSKI$(0)` / `DSKO$ 0,700,1` Syntax error, `DSKO$` Missing
; operand (FRMEVL's), a string Type mismatch, drive 3.. Bad drive name, 2 the B: swap prompt (drv_select).
hk_dski:
                call    hkd_chr             ; HL -> `(`
                cp      '('
                jr      nz, hkd_syn
                call    hkd_chr             ; HL -> the drive
                call    hkd_ds              ; DE = the sector, the drive selected; HL at the byte after it
                cp      ')'
                jr      nz, hkd_syn
                call    hkd_chr             ; past `)`
                push    hl
                ld      hl, (DSKBUF_PTR)    ; HL = the buffer, DE = the sector
                call    read_sector
                call    hkd_chk             ; a failure raises its code
                ld      hl, FAC + 4         ; "": a length-0 descriptor in DAC itself
                ld      (FAC + 2), hl
                ld      (hl), 0
                ld      a, 3
                ld      (FACTYP), a         ; VALTYP 3
                pop     hl                  ; HL = the text past `)`
                jp      hk_fn_exit          ; (HL kept: it is BASIC's text pointer here)
hk_dsko:
                call    hkd_ds              ; DE = the sector, HL at the statement's end (NEWSTT checks it)
                push    hl
                ld      hl, (DSKBUF_PTR)    ; HL = the buffer, DE = the sector
                call    img_inval           ; D-COPYSLOW step 3 S2: DSKO$ may write the FAT (A, F only)
                call    fatprim_write_sector
                call    hkd_chk
                pop     hl
                jp      fb_stmt_end
; hkd_ds -- `d,s` at HL (CHRGTR's state): the drive (0..2; 3.. Bad drive name, not a byte Illegal function call),
; selected, then `,`, then the sector. out DE = the sector, HL past it, A = (HL).
hkd_ds:
                call    hkd_num             ; DE = the drive
                ld      a, d
                or      a
                ld      a, 5                ; (flags kept) not a byte: Illegal function call
                jr      nz, hkd_raise
                ld      a, e
                cp      3                   ; D-DSKIB: 2 is B:, the swap prompt (dskib_run.out)
                ld      a, 62               ; Bad drive name (DSKI$(3,0), measured)
                jr      nc, hkd_raise
                ld      a, e
                ld      (DK_FCB_DRV), a
                push    hl
                call    drv_select          ; DSKI$ / DSKO$ go straight through DSKIO, past fat_mount
                pop     hl
                ld      a, (hl)
                cp      ','
                jr      nz, hkd_syn
                call    hkd_chr             ; past `,`
                call    hkd_num             ; DE = the sector
                ld      a, (hl)
                ret
hkd_chk:                                    ; after the sector I/O: CF = failed
                ld      a, (DISKOP_ERR)     ; the mapped code (70 offline, 69 I/O, ...)
                ret     nc
hkd_syn:
                ld      a, 2                ; Syntax error
hkd_raise:
                jp      hk_err_exit
; hkd_chr -- CHRGTR ($4666, through CALBAS): HL past blanks to the next byte, A = it.
hkd_chr:
                ld      ix, $4666
                jr      hkd_calbas
; hkd_num -- FRMEVL ($4C64) at HL, the value as an integer in DE (fb_int); HL past the expression.
hkd_num:
                ld      ix, $4C64
                call    hkd_calbas
                jp      fb_int
hkd_calbas:
                call    $0159               ; CALBAS
                ei                          ; C-BIOS's CALSLT returns DI: the clock runs during the I/O
                ret
"""
k = k[:a] + new_dsk + k[b:]
k = sub1(k, "                hookrow H_DSKO, hk_dsk       ; D-DSKLOCAL: the sector I/O runs HERE now\n",
         "                hookrow H_DSKO, hk_dsko      ; D-DSKLOCAL: the sector I/O runs HERE now\n", K)
k = sub1(k, "                hookrow H_DSKI, hk_dsk       ; (a sub-ROM tenant behind a presence-only hook before)\n",
         "                hookrow H_DSKI, hk_dski      ; (MS-BASIC's convention since D-FOREIGNBASIC slice B)\n", K)
# the function exit keeps HL (DSKI$ returns BASIC's text pointer in it; RDPRIM keeps HL)
k = sub1(k, """hk_fn_exit:
                ld      hl, 8               ; 3 CALLF words + BASIC's
""", """hk_fn_exit:
                ex      de, hl              ; HL (DSKI$: the text past `)`) rides in DE across the drop
                ld      hl, 8               ; 3 CALLF words + BASIC's
""", K)
k = sub1(k, """                add     hl, sp
                ld      sp, hl
hfx_page:""", """                add     hl, sp
                ld      sp, hl
                ex      de, hl              ; HL back (RDPRIM reads D and (HL), keeps HL)
hfx_page:""", K)
# fb_int in the $75A5 run
k = sub1(k, """ho_tpl_end:
                ds      $75A5 - $, $00
""", """ho_tpl_end:
; fb_int -- D-FOREIGNBASIC slice B: FRMEVL's number in DAC (VALTYP 2: DAC+2; 4 / 8: BCD, the reference's shape on
; both BASICs) as an integer in DE, truncated toward zero; a string Type mismatch, past -32767..32767 Overflow.
; HL kept. Clobbers A, BC.
fb_int:
                ld      a, (FACTYP)
                cp      3
                ld      de, (FAC + 2)
                ret     c                   ; VALTYP 2: the integer
                ld      a, 13               ; (flags kept) a string: Type mismatch
                jr      z, fbi_raise
                push    hl
                ld      hl, FAC
                ld      b, (hl)             ; B = sign / exponent (excess 64)
                ld      a, b
                and     $7F
                ex      de, hl
                ld      hl, 0
                sub     $41                 ; the integer digits - 1; CF: below 1
                jr      c, fbi_sign
                cp      5
                jr      nc, fbi_ovf         ; 6 digits or more
                inc     a
                ld      c, a                ; C = the integer digits
                cp      5
                jr      nz, fbi_lp
                ld      a, (FAC + 1)        ; five digits: 33xxx.. would wrap 16 bits -- Overflow up front
                cp      $33
                jr      nc, fbi_ovf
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
                bit     7, h
                jr      nz, fbi_ovf         ; 32768..: Overflow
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
fbi_ovf:
                ld      a, 6                ; Overflow
fbi_raise:
                jp      hk_err_exit
fbi_add:                                    ; HL = HL * 10 + (A & 15)
                push    de
                and     $0F
                add     hl, hl
                ld      d, h
                ld      e, l
                add     hl, hl
                add     hl, hl
                add     hl, de
                ld      e, a
                ld      d, 0
                add     hl, de
                pop     de
                ret
                ds      $75A5 - $, $00
""", K)
open(K, "w").write(k)

# ---------------- main: ex_dsko / str_dski / dsk_core ----------------
E = "basic/str-engine.asm"
e = rd(E)
e = sub1(e, """ex_dsko:
                inc     hl                  ; HL -> bytes after the DSKO$ token
                ld      a,DISKOP_SEL_DSKO
                ld      de,H_DSKO
                call    dsk_core
                jp      exec_stmt
""", """ex_dsko:
                ; 🔁 D-FOREIGNBASIC slice B (2026-12-04): H.DSKO CALLED AS MS-BASIC CALLS IT (HL past DSKO$, A = its
                ; byte -- scratchpad/AE_sliceB_hooks.out); the disk ROM parses, writes and leaves through NEWSTT, as
                ; KILL (ex_kill). Unclaimed (no disk ROM): Illegal function call, before any argument is read.
                call    zb_chrgtr
                call    H_DSKO
                jp      gb_illegal
""", E)
ds_a = e.index("; --- dsk_core: the shared half of DSKO$ d,s and DSKI$(d,s) (D-DSKIO) -----------\n")
ds_end_m = """                ret     z                   ; HL = the cursor after `s`
                jp      disk_error          ; DSKIO error -> its code (D-DISKERR)
"""
if e.count(ds_end_m) != 1:
    sys.exit("REFUSE dsk_core end")
ds_b = e.index(ds_end_m) + len(ds_end_m)
e = e[:ds_a] + """; (dsk_core, DSKO$ / DSKI$'s shared half -- the selector in A, the cursor in BC, one crossing (D-DISKREST slice 3) --
; is GONE with D-FOREIGNBASIC slice B, 2026-12-04: both hooks are MS-BASIC's now, the parse and the errors the disk
; ROM's (disk/kernel.asm hk_dski / hk_dsko).)
""" + e[ds_b:]
open(E, "w").write(e)

S = "basic/strvar.asm"
s = rd(S)
s = sub1(s, """str_dski:
                call    inc_skip_paren      ; past the name and any blanks: '(' ?
                jp      nz,str_eval_no
                inc     hl
                ld      a,DISKOP_SEL_DSKI
                ld      de,H_DSKI
                call    dsk_core            ; HL = the cursor after `s`
                ld      a,(hl)
                cp      ')'
                jp      nz,str_eval_no
                inc     hl                  ; HL past ')'
                push    hl                  ; the cursor past the operand, for str_pub_ok
""", """; 🔁 D-FOREIGNBASIC slice B (2026-12-04): H.DSKI CALLED AS MS-BASIC CALLS IT -- AT the token, HL on it, A = it
; (scratchpad/AE_sliceB_hooks2.out); the disk ROM reads `(d,s)`, the sector, and returns past this routine's
; `call` with HL past `)` (hk_dski). IX / IY guarded: the evaluator needs both, the CALLF clobbers them.
str_dski:
                push    ix
                push    iy
                call    dski_hook           ; HL = the text past `)`
                ei                          ; a CALLF returns with interrupts OFF
                pop     iy
                pop     ix
                push    hl                  ; the cursor past the operand, for str_pub_ok
""", S)
s = sub1(s, """                xor     a
                ld      (STRSCR),a          ; length 0: the empty string
                jp      str_mkf_desc
""", """                xor     a
                ld      (STRSCR),a          ; length 0: the empty string
                jp      str_mkf_desc
dski_hook:
                ld      a,DSKI_TOKEN        ; A = the token, as MS-BASIC's
                call    H_DSKI              ; a disk ROM leaves past our `call`; unclaimed (RETs) it returns:
                jp      gb_illegal          ; no disk ROM -> Illegal function call
""", S)
open(S, "w").write(s)
print("edited", K, E, S)
