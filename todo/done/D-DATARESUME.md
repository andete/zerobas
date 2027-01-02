- [x] **D-DATARESUME — After a bad DATA item, RESUME to a READ that starts its line keeps the DATA line's number**

  🎚️ TIER 6 — every edge: a bad item, a handler that moves the DATA position, a plain RESUME, and a second error in that line.

  🤖 **AUTONOMOUS** — measured: [`data_error_line.out`](../../evidence/data_error_line.out), its row `RESUME`.

  `25 READ A:ERROR 5`, with a handler that does `RESTORE 80:RESUME`: the second error is in line 25 on the VG-8020 and in the
  DATA line here. The VG-8020 starts the line afresh; with the READ inside the line both name the DATA line. RESUME would have to
  know that the statement is the line's first: `ERRRESUME_TXT` holds only its address, and the bytes in front of it do not tell.
      ✅ **CLOSED 2027-01-02** (Joost: yes): a known difference, kept. It is in [the list](../../docs/known-differences.md). A program that runs into it gets an item of its own.
