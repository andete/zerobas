- [x] **D-BUFINCTLJ — BUFIN's ^J (0Ah) inside a line: a new screen line, nothing stored, as the references**
      🎚️ TIER 6 — every edge; found by the companion DOS project's cmd_edit script on all four references.
      🤖 **AUTONOMOUS**

      📏 **MEASURED (2026-12-19, evidence/AE_buftmpl.out, rows ctlj*):** on the CF-3300, ^J echoes CR LF and input goes
        on; the ^J is not stored and uses no template position (`x` ^J RIGHT RIGHT over `QRS`: `xRS`); a BS after it
        takes the previous character off the line. Ours stored it (`xy\nzw`) and echoed `^J`.
      ✅ **FIXED (2026-12-19):** cinl_ctl answers 0Ah with CR LF (ed_msg) and goes back to the key loop. Every
        template row SAME but ctljbs, whose line agrees: the BS after the CR LF wraps to the last column of the line
        above, LINLEN 29 on the CF-3300 (a Japanese machine), 37 on ours.
