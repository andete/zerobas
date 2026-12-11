- [x] **D-DISKROMGUIDE — Enough documentation that writing a new disk ROM from scratch is almost trivial**
      🎚️ OTHER — the documentation deliverable (MISSION.md's second goal).
      🤖 **AUTONOMOUS** — the audit and the guide page; the contract pages grow as D-FOREIGNBASIC / D-FOREIGNCHAN
        measure, one interface per slice.
      🧭 JOOST 2026-12-08: "In the end, in the ideal world we should have enough information that writing a new disk
        rom from scratch almost becomes trivial." On the measured hook contract: "extremely valuable information."
      The test: could someone write a working MSX1 disk ROM from docs/ alone, without reading our source? Today the
        pieces are spread: the boot and hand-over (docs/concepts/disk-rom-host.md), the disk BIOS entries and work
        area (docs/disk/), the BDOS calls (docs/bdos/), FAT12 and the errors (docs/concepts/disk.md), the BASIC hook
        contract ([disk-basic-hooks.md](../../docs/archive/disk/disk-basic-hooks.md); its "What is not yet
        measured" list is this item's hole list for that step).
      ➡️ 1. A guide page (disk/docs/writing-a-disk-rom.md): the order a disk ROM's life runs in (header and INIT,
           claiming RAM and hooks, the BIOS entries, BASIC's hooks and the entries it calls back, the file channels,
           MSX-DOS and the way back), each step one paragraph and a link to the page that states its contract.
         2. Audit it as a checklist: for each step, is the contract stated on a product page with evidence, or only
           in an item, the history or scratchpad? Each hole is a line here, filled when its interface is measured.
         3. Pull measured contracts out of todo/history/D-FOREIGNBASIC.md and the D-FOREIGNCHAN item first.
      🧭 JOOST 2026-12-08, the same conversation: "besides that material, also how the lowlevel driver works?" and
        "and the internal pins we discovered". So the guide also covers:
         4. The low-level driver: the disk interface's hardware as our driver uses it (the FDC's registers and
           commands, drive / side / motor select, the per-byte DRQ timing and why the transfer loops are timed, the
           lost-data window, the interface variants in docs/disk/ and disk/docs/). Source: disk/driver.asm and the
           tier-2 notes in disk/docs/; today it is spread over notebooks, not a product page.
         5. The internal pins: every fixed address inside a disk ROM that outside code calls or reads (the $4010
           DSKIO table, the kernel entries MSX-DOS and the stock BASIC jump to, the pads that put them there), each
           with who calls it, what it must do, and how it was found. Start from docs/disk-rom-layout.md (the
           68 pads) and the pinned labels `make basic-reloc` parses.
      🧭 JOOST 2026-12-08: "quite a lot of info that currently lives in code comments that could just be a ref to a
        doc there". So each page this item writes also slims the source: a comment that restates the contract the
        page now holds becomes a one-line pointer to the page's section; what stays local is why THIS instruction is
        as it is (a timed loop, a flag a caller reads, a pin). Today disk/*.asm and *.inc are 4,476 comment lines of
        13,899 (32 %; equates.inc 65 %, init.asm 60 %, driver.asm 33 %). The clean-room attestation in each header
        stays (tools/audit_citations.py). Comment-only moves build byte-identical.
      🧭 JOOST 2026-12-08, on how C-BIOS takes this: "I think 1 is the only sensible solution". The product pages
        this item writes live in disk/docs/ and ship with the disk-ROM sources, so a port that takes only the
        hand-off files still has every page a comment points at. A pointer names the file and its section (e.g.
        `; see docs/archive/disk/disk-basic-hooks.md, "Output"`), never a docs/ page outside disk/. docs/ pages may link in.
      🧭 **JOOST 2026-12-10: THE FORMAT, settled on three sample pages** ("I like the sample", "H.BAKU looks super",
        "happy with the docs plan"): [README.md](../../disk/docs/README.md) (the sample, promoted),
        [hooks/H.BAKU.md](../../disk/docs/hooks/H.BAKU.md), [bdos/FOPEN.md](../../disk/docs/bdos/FOPEN.md),
        [fixed/5C11.md](../../disk/docs/fixed/5C11.md).
        - Layout: disk/docs/README.md, overview/ (short narrative pages), and one page per entry in bios/, bdos/,
          hooks/ and fixed/; index-by-address.md. Names only, no chapter numbers. Mermaid diagrams.
        - Every entry page: what it is, Called by, In / Out, Behaviour, Errors, Our implementation, Differences,
          Evidence, Not yet measured, See also. Every term the page uses is defined on it (or linked).
        - The page carries its own digest of what was measured (a table); raw logs are linked as raw logs, with a
          key to reading them, never as the only evidence.
        - Only functional pages ship: the tier2-*/spec-* notebooks move to docs/archive/disk/. Shipped pages link
          by relative path only inside disk/; a check refuses any other relative link. Evidence links become
          commit permalinks (a tool pins them; the gate flags one whose file has changed since its commit).
        ✅ 2026-12-10: the BDOS, BIOS, hook, fixed and overview pages are written; disk/docs holds only them, the
          notebooks are in docs/archive/disk/; `make disk-docs-links-check` (tools/disk_docs_links.py, a static
          gate unit) refuses a relative link leaving disk/ and a stale permalink (`--pin`, `--refresh`). Left:
          the comment pointers.
        ✅ 2026-12-10: the comment pointers. The hook, BIOS, BDOS and INIT handlers' headers point at their pages
          (each removed fact checked on the page first; 12 pages gained one); disk-code-home.md is split (§2, §4,
          §5 into disk/docs/overview/); disk/ comments cite disk/docs pages wherever a page carries the fact, and
          audit_citations counts `disk/docs/`. What still names a docs/ notebook is a design or register contract
          no page holds (about 80, page environment, relocation, kernel register captures), kept by Joost's answer.
        ➡️ Order: the BDOS pages (from docs/bdos/), the BIOS entries (from docs/disk/), the hooks (from
          disk-basic-hooks.md), the fixed addresses, then the overview pages; the archive move and the link
          tools alongside; then the comment pointers.
      🧭 **JOOST 2026-12-10, on the pointers that still leave disk/** (asked one by one):
        - docs/disk/disk-code-home.md is **split**: §4 (the shared FAT bodies) and §5 (RAM) move to
          disk/docs/overview/, since a port builds those bodies into the disk ROM; §2 folds into
          overview/basic-hooks.md; §1, §3 and §6 (zerobas's main / disk split) stay in docs/disk/, and a comment
          citing them says so in words, with no path.
        - A **source citation** to a spec notebook or a rule ID outside disk/ (tier2-*, spec-*, docs/archive/disk/,
          docs/bdos|bios|disk R-* ids, docs/ram-atlas.md, lptverb-*) becomes `disk/docs/<page>, Evidence`, the
          page that now carries the measurement; tools/audit_citations.py learns `disk/docs/` as citation
          vocabulary first. Batches build byte-identical and are gated.
        - The exception: a clean-room line citing **docs/allowed-sources.md** for a source's grade stays (it cites
          the project's policy, as the attestation header does).
      🧭 **JOOST 2026-12-10, on what ships to C-BIOS:** "I want the docs shipped with C-BIOS to be all useful and
        digestable by humans". disk/PROVENANCE.md is zerobas's own log and does not ship: the 23 source headers name
        it as zerobas's file. port-readiness.md and cbios-integration.md are zerobas's working notes and stay in
        docs/disk/ (Joost does the port himself). disk/docs/porting.md was a draft Claude offered from the
        integration note; Joost: "porting doc is fine".
      🧭 **JOOST 2026-12-10, on the first BDOS batch: gaps found while documenting are filed.** Before a page lists
        something as not measured, check the spec pages (docs/bdos/, docs/disk/), the `bdos-acceptance` rows and the
        items, open and done: the first batch had called write protect, a full directory and the DTA unmeasured
        while BDOSXW, BDOSX5, BDOSX9 and D-WPFILE had measured them. What is left goes into
        [D-DOCGAPS](../open/D-DOCGAPS.md), by page.
      ✅ **DONE (2026-12-11).** The release's known differences on overview/differences.md and their entry pages
        (H.PARD, H.BINS, H.FIELD), H.TIMI's 60 Hz line, and overview/file-channels.md's "How a channel writes and
        reads" (the record, the held half-sector, CLOSE's order, BLOAD's stream, the speeds). What no measurement
        covers yet is [D-DOCGAPS](../open/D-DOCGAPS.md), page by page.
