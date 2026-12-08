; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; sprtrap-body.inc — the SPRITE collision trap's event source.
; ===========================================================================
; docs/spec-traps-t4-sprite.md. Samples the VDP sprite-collision status once
; per frame and raises the SPRITE entry's PENDING bit. The parse surface
; (`ON SPRITE GOSUB`, `SPRITE ON|OFF|STOP`) is page-1 code elsewhere; dispatch
; is the shared check_traps.
;
; A `.inc` body inlined into htimi_guard, not a routine: it runs on the ISR
; path ahead of the page-1 slot test, and there is exactly one call site.
;
; The source is `STATFL`, not a port read (spec §2). C-BIOS's $0038 handler does
;       in   a,(VDP_STAT)
;       ld   (STATFL),a
;   ... then call H_TIMI
; and S#0 is read-to-clear, so anything hanging off the H.TIMI seam runs after
; the BIOS has already consumed the collision bit; a second port read there can
; never see it. STATFL is written before the hook, so it holds the current
; frame's sample with no one-frame lag. Measured 198/200 and 199/200 hits on the VG-8020 and the repack build,
; 0/200 on both no-collision controls.
;
; A level, sampled per frame, not an edge. While two sprites overlap the
; reference fires every frame: 31 fires against a JIFFY delta of 30 over the
; same window (spec §1.1). So there is no edge shadow and no arming seed; bit 6
; of the SPRITE entry stays unused, and a collision that predates `SPRITE ON`
; fires immediately (measured). Do not "harmonise" this with ep_strig's edge
; detection.
;
; Why page 0 and not event_poll (spec §3.1): event_poll is page-1 resident and
; htimi_guard skips it whenever a sub-ROM page-1 tenant owns page 1, and
; tenants such as bload_tenant and title_tenant do write VRAM. Page 0 is
; untouched during a page-1 tenant, so a page-0 stanza is correct by
; construction, like htimi_guard itself and keytrap.asm. It touches only RAM,
; so it has no page-1 dependency.
;
; Interrupt discipline: runs on the $0038 ISR path with interrupts disabled,
; ahead of htimi_guard's slot test. htimi_guard has already pushed AF and
; reloads A right after this body (`in a,(PSLTREG)`), so A is free here; HL is
; not, and is saved on every path including the not-armed fast-out.
;
; Repack-only, like the rest of the trap machinery.
;
; CLEAN-ROOM: own-design. STATFL ($F3E7) and S#0 bit 5 are the PUBLISHED MSX work
; area and VDP status-register contract; the C-BIOS ISR ordering quoted above was
; read from C-BIOS SOURCE, which is a build input, not a stock reference ROM. No
; ROM bytes lifted.

                push    hl
                ld      hl,ZTRAP+ZTI_SPRITE*ZTRAP_ENTSZ
                bit     0,(hl)              ; state bit 0 = ON (01) or SERVICING (11);
                jr      z,sp_done           ; OFF (00) / STOP (10) are not sampled
                                            ; SERVICING counts so a collision during the
                                            ; handler latches and fires after RETURN
                ld      a,(STATFL)          ; the ISR's S#0 copy for this frame
                and     $20                 ; bit 5 = C, the sprite-collision flag
                jr      z,sp_done
                ; Reading STATFL does not consume the flag, so an enabled trap does not
                ; change what a program sees through VDP(8). Measured: VDP(8) reads $BF
                ; while colliding whether the trap is enabled or not (spec §1.6).
                set     2,(hl)              ; the entry's PENDING (ZTS_PENDING)
                ld      (TRAPPEND),a        ; wake the run-loop dispatcher; A is still the $20
                                            ; left by the `and`, and TRAPPEND is only a
                                            ; nonzero-means-pending gate
sp_done:
                pop     hl
