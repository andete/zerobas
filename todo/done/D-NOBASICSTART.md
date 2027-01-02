- [x] **D-NOBASICSTART — C-BIOS without BASIC crashes after the disk ROM's date question**
      🎚️ TIER 3 — filed 2026-12-22, seen while testing the BLT disk calls.
      🤖 **AUTONOMOUS** — a disk ROM fix; the disk ROM is the hard budget, so measure the room first.
      With no disk that starts, the disk ROM asks the date, and RETURN then crashes a zerobas_CBIOS_*_DISK machine: RAM reads $FF,
      or the machine starts over ([`AE_xhookorder.out`](../../evidence/AE_xhookorder.out), the last three machines). Cause: hrunc_tail
      (disk/kernel-errtext.asm) always enters BASIC through its fixed addresses, and there is none. Wanted: with no BASIC, H.RUNC
      returns, so that C-BIOS shows its "no cartridge" message.
      ✅ DONE 2026-12-22: H.RUNC returns when TXTTAB ($F676) is 0, for 5 bytes of the disk ROM. TXTTAB is $8001 there on the CF-3300,
        NMS 8250, FS-A1WSX and zerobas, and 0 on C-BIOS
        ([`AE_xhrunctxt.out`](https://github.com/andete/zerobas/blob/a5bdd13140ed5c45b33102430ac6f1ed3698c512/evidence/AE_xhrunctxt.out)). All three C-BIOS machines then show "No cartridge found.", without a disk
        and with one that does not start: `make nobasicstart-acceptance`, red with the old ROM.
      ➡️ The disk ROM does not use the clock chip: [D-DISKCLOCK](D-DISKCLOCK.md).
