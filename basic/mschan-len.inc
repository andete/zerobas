; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause
;
; mschan-len.inc -- din_call's EOF, LOF and LOC arms and its common exit (basic/mschan-in.inc has the contract).
; Included by basic/field.asm, in the pad in front of a pin.
; CLEAN-ROOM: own code; the hooks' frames are this project's measurements (docs/archive/disk/disk-basic-hooks.md).

din_len:
                ld      bc,din_out
                push    bc                  ; where the handler returns
                cp      6
                jr      z,din_lof
                jr      nc,din_loc
                call    H_EOF
                ret                         ; unclaimed: to din_out
din_lof:
                call    H_LOF
                ret
din_loc:
                call    H_LOC
                ret
din_out:
                ei
                pop     ix
                ret
