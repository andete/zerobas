; Copyright (c) 2026 Joost Yervante Damad
; SPDX-License-Identifier: BSD-2-Clause

; grpdev.asm -- a character for a GRP: file. Reached only by `jp` (ext_call, by the file's device).
; Clean-room: own design; every behaviour here is a black-box measurement of the VG-8020 (evidence/opengrp*_probe.out,
; evidence/grpheader_probe.out). No disassembly, no reference ROM bytes read. See basic/PROVENANCE.md.

