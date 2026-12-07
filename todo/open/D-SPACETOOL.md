- [ ] **D-SPACETOOL — Z80 SPACE AND THE ASSEMBLER: MEASURE, THEN DECIDE (AN EXTERNAL PLACER? EMBRACE THE PINS?)**
      🎚️ TIER 2 — reasonable time: room work is ~14% of all commits since 2026-08 (468 of 3406 subjects), much of it
      MOVING code between pinned regions rather than saving bytes.
      🔭 SCOUT-THEN-ASK — steps 2 and 3 measure only; whether to build a placer / embrace the pins is Joost's call.
      🧭 **JOOST 2026-12-07: "yes, go with the recommendation"** of [decision-assembler-linker.md](../../docs/decision-assembler-linker.md):
        stay on pasmo; the placer is design A; step 2 comes first. The strict check over pasmo's trace (option C's
        useful half) is done: `make asm-strict-check` fails on an address written twice (an overlapping `org` or a
        negative `ds`), in the STATIC tier.
      🧭 **JOOST 2026-12-05:** "finding z80 space: here I think we should probably make a dedicated tool ... not re-invent
      the wheel all the time"; "compiler limitations: I wonder if pasmo limitations are making us trip on the same issues
      over and over again ... I'm not convinced yet"; "are you keeping in mind we eventually need to port the changes to
      C-BIOS?"; "I feel we're going over it too lightly"; then "do step 1 only now", and: write steps 2 and 3 down for
      later, with ALL the placer considerations, and "I do wonder if we should embrace pinned addresses instead of work
      around them... they kind of dictate what code lives near them?"

      ✅ **STEP 1 DONE (2026-12-05): THE SIZE PROFILE + FRAGMENTATION MAP** -- [`space_profile.py`](../../scratchpad/space_profile.py), read-only, output
        [`AE_space_profile.out`](../../scratchpad/AE_space_profile.out). Instrument: pasmo's own `-d` trace (pass 2) from the Makefile's command lines, refused
        unless the image rebuilds byte for byte; it RECONCILES every image byte (code+data / reserved DEFS / free pad in
        front of a pin / ORG gap) and prints the reconciliation. Three instrument faults found by that reconciliation:
        long DEFB / DEFW continue on bare hex lines (370 B hidden in the disk ROM), DEFW counts words, and the disk ROM's
        FDC window $7F80..$7FBF is $00 but never room. RESULTS (never quote them later -- re-run):
        - disk: 16253 B used, **65 B free in 29 pads** (largest 9 B, 25 pads of 1-3 B); 64% is disk/kernel.asm.
        - sub: 32727 B used, **36 B free in 2 pads** -- the tightest image; graphics.asm 4.8 KB, math tables 1.6 KB,
          the keyword table 1.2 KB.
        - main (BASIC above $2BB1): 21867 B, **366 B free in 14 pads** (largest 109 B at $733F); program / float-arith /
          expr / files / str-engine are 45% of it.
        - ➡️ Packing alone can never fund a feature in the disk ROM (65 B is everything); a placer's value there is the
          LABOUR it removes, not bytes. Room comes from carving.
      📏 **THE PIN MEASUREMENT (2026-12-05, the first instruction at each pinned address, same trace):** disk 72 pins hit:
        **50 are a bare `jp` veneer** to a body elsewhere, 21 start real code, 1 data; main 16: 7 veneers, 7 code, 2 data;
        sub 11: 1 veneer, 1 jr, 7 code, 2 data. Each veneer is 3 B and the region after it hosts UNRELATED code.
        ⚠️ **CORRECTED 2026-12-07 (step 2):** the disk count read pins from every file under disk/ and basic/; 7 of
        the 72 come from BASIC files the disk build does not include. The disk ROM has **65 pins**, 48 of them veneers.

      ➡️ **STEP 2 (an experiment, no committed build change): PACK THE DISK ROM.** Using the step-1 trace: cut the image
        into BLOCKS (maximal code runs with no fall-through in or out -- `_is_terminator`, as the dup-span tooling already
        does), collect the HOLES between pins, and pack with constraints (below); then report: the contiguous room that
        appears, how many `jp` become `jr` when callers sit near their targets, and -- the pin question -- how many
        veneers could be replaced by the body itself at its pin (its head fits before the next pin, or a head + tail
        jump still saves bytes). Output a number, not a source change. If the number is small, carving is the only lever
        and step 3's scout comes first.
      ✅ **STEP 2 DONE (2026-12-07):** [`space_pack.py`](../../scratchpad/space_pack.py), read-only, output
        [`AE_space_pack.out`](../../scratchpad/AE_space_pack.out); it refuses unless the cut reconciles to the image byte for
        byte and the gaps minus movable code equal the free pads. RESULTS (re-run, never quote):
        - 720 blocks in 518 clusters (402 JR / DJNZ edges join blocks; a cluster moves whole, in order). 70 clusters
          are fixed (they hold a pinned block, span two regions, or hold fmt_off); 448 movable, 15425 B.
        - **Placement works:** every movable cluster packs back into the gaps between the fixed blocks.
        - **Consolidation:** today's largest pad is 9 B; after packing, one hole of at least 51 B (first-fit-decreasing;
          at most 65 B, all free room).
        - **Veneers:** of 48, 15 bodies fit at their pin (BDOS bodies: open, close, create, CONIN, CONOUT, the dates,
          ...), saving 45 B, and the rest still packs (110 B free). 22 bodies are larger than the room at their pin,
          9 veneers jump to another pin, 2 bodies are fallen into.
        - ➡️ The gain in bytes is small (about 110 B, one contiguous hole); the placer's value is the labour and topic
          order. JP -> JR after a repack is not measured (it needs design A's fixpoint loop).
      🧭 **JOOST 2026-12-07 -- A REQUIREMENT FOR THE PLACER:** "I think the placer makes sense, however if it doesn't
        keep jr vs jp in mind that is only half the story". So branch form is part of placement, not a later pass:
        - every JP / JP cc (Z, NZ, C, NC) to a disk-ROM target is a 1 B saving when placed within JR reach: 285 today,
          4 already in reach (the hand conversions took the rest); its caller and target pull together;
        - a JR (694) or DJNZ (54) is a soft constraint: breaking it costs +1 B (JR -> JP) or +2 B (DJNZ -> DEC B / JP NZ),
          paid only when the move it allows saves more;
        - sizes change addresses, so place -> choose branch forms -> re-place until nothing changes;
        - pasmo cannot choose the form itself: a macro testing a forward label's distance in IF fails ("Symbol is
          undefined", tested 2026-12-07). The placer writes the choice as the plain `jr` / `jp` in the source, beside
          the addresses it writes to layout.inc; the source stays plain pasmo (C-BIOS-portable).
      🧭 **JOOST 2026-12-07 -- ADJACENCY AND CALL / RET:** "if two pieces of codes are linked together by a single jp or
        jr or call, the most optimal placement is after each other ; we also need to consider call / ret". Counted the
        same day (disk ROM, one-off, re-count before quoting):
        - **fall-through removes the branch:** an unconditional `jp X` / `jr X` at a block's end disappears when X is
          placed right after it (3 B / 2 B). 152 JP + 17 JR such links lead to targets nothing falls into yet; 119 of
          those targets have exactly one such link, 18 have several (only one can fall in). 149 targets are already
          fallen into. Joined blocks become one longer chain, which packs less freely: a trade-off the placer weighs.
        - **call / ret:** `call X` + `ret` (a tail call, `jp X` or fall-through) occurs 0 times today -- hand carving
          took them all. 351 disk-ROM routines are called, 138 of them once; putting a once-called body in its
          caller saves `call` + `ret` (4 B), but that is a code transform (the body goes in the middle of the
          caller), not placement, and it is safe only when the body does not read its return address or the stack
          depth and has one `ret`. It belongs to the step-3 scout, with the placer supplying the room.
        - **pins:** a block whose last `jp` targets a pinned body falls into it only if it ends exactly at the pin --
          the placer can try it when the sizes fit.
      🧭 **JOOST 2026-12-07 -- CONDITIONALS:** "and are you also keeping conditionals in mind?" Counted the same day
        (disk ROM, re-count before quoting): 95 `jp cc`, 548 `jr cc`, 18 `call cc`.
        - a conditional never vanishes by fall-through (the other path continues), but it gains or loses JR reach like
          any branch: `jp cc` -> `jr cc` saves 1 B for Z / NZ / C / NC only (7 `jp cc` use PO / PE / P / M: no JR form);
          a `jr cc` pushed out of reach costs +1 B;
        - **inversion:** a conditional right before an unconditional (`jp z,A` / `jp B`) lets EITHER target fall in, by
          flipping the condition (`jp nz,B`, then A follows): 16 such pairs (9 `jr cc`, 7 `jp cc` first). The placer
          picks the successor that saves most;
        - a conditional to a bare `ret` becomes `ret cc` (-2 B / -1 B): 0 today, hand carving took them; it is a scout
          rule, independent of placement;
        - `call cc` has no shorter form; it is in the model only as an edge that pulls code together.
        First placer milestone: the same measurement as step 2 with branch forms and adjacency in the loop -- how many
        of the 285 JP become JR, how many of the 169 unconditional links become fall-through, the JR / DJNZ broken, and
        the net bytes.
      ✅ **FIRST PLACER MILESTONE DONE (2026-12-07):** [`space_place.py`](../../scratchpad/space_place.py), read-only, output
        [`AE_space_place.out`](../../scratchpad/AE_space_place.out). It reuses step 2's cut; refuses unless its layout
        function, given today's order and forms, reproduces every block address and branch target; and checks every
        result with an independent verifier (every block once, fixed blocks and spans in place, each short branch in
        reach, each dropped jump falling into its target, no bin overflow), itself knifed with a planted bad drop and
        a planted out-of-reach JR. Kept together and frozen: 8 spans from `a - b` label differences (RAM templates,
        table sizes) and 4 blocks a `label + n` operand points into. RESULTS (re-run, never quote):
        - today's layout, branch forms only: +4 B (4 JP -> JR the hand sweeps left);
        - **placing from scratch fails**: every movable block re-placed by affinity breaks ~370 JR and overflows by
          ~250-315 B, with or without adjacency. Today's hand layout already holds the JR locality;
        - **today's layout + one adjacency move at a time, each kept only if the whole ROM gets smaller** (moving a
          bin's trailing blocks into the room a move frees, when the jumper's bin is full): 73 fall-throughs
          (211 B), 9 JP -> JR, 31 JR -> JP, **net +189 B: 254 B free instead of 65**, largest hole 51 B. Greedy, so a
          lower bound.
        - ➡️ The placer must IMPROVE today's layout, not rebuild it: moves that pay, verified each time. That also
          keeps every diff small and reviewable (and portable to C-BIOS).
        - Not yet: consolidating the 254 B into fewer holes; the 41 moves that do not fit even with eviction; the
          once-called bodies and `ret cc` rules (step 3).
      ✅ **THE PLACER, FIRST RUN ON THE DISK ROM (2026-12-07, Joost: "yes"):** [`tools/placer.py`](../../tools/placer.py)
        `--plan` / `--apply` / `--check`; the run's edit log is [`AE_placer_apply.out`](../../scratchpad/AE_placer_apply.out).
        It maps each block to its source lines (611 of 694 match line for line; the rest stay), moves whole blocks
        with their own comment, removes the jumps that become fall-throughs, and rewrites `jp` / `jr` by reach.
        After `make`, `--check` found all 1265 labels at the planned address.
        RESULT: 56 fall-throughs, 5 JP -> JR, 22 JR -> JP, **net +142 B: 207 B free instead of 65 B**.
        Lessons the runs taught (each now in the tool):
        - **a FULL gate caught what every static check passed:** BDOS $05 printed nothing. $5465 (LSTOUT) is an
          entry with no pad -- held only by the 3-byte veneer at $5462 in front of it -- and it drifted to $546C. A
          label named for its own address is now a pin, and the code back to the previous pin keeps its exact size;
        - removing the veneer at $47D1 dropped its comment, which tools/entry_table.py reads to tie the entry to
          WRZER: a removed labelled jump now keeps label and comment;
        - data can be executed (`db $01` swallowing the next instruction as `ld bc,nn`): blocks end only after a
          jump or return, and a block with data before an instruction, or a jump before its end (a table), keeps
          its branch forms; neighbouring one-jump blocks (a labelled table) stay together;
        - the RAM atlas's DOS run moved 42 stack-area writes ($D4EF.., $DBxx) between BIOS and MSX-DOS writers:
          interrupts landing at other depths once the timing shifted; re-measured and re-rendered;
        - only a pin holds an address; any other unmovable block follows what precedes it in the source (the first
          apply put 290 labels off by 5..23 B: the model had held `hook_tab` at its address);
        - a frozen JR that a move pushes out of reach refuses the move; a DJNZ is never broken (DEC B + JP NZ
          changes the flags);
        - the verifier's flipped-join check was wrong (the condition's old target follows, not the jump's);
        - a block's comment starts at the line naming it, else its `; --- ---` / `; === ===` header, else after the
          last empty `;` (calbak and hdl_direct had dragged other code's paragraphs along);
        - moved comments that say "below" / "above" are flagged for review (3 were false and fixed by hand);
        - no move may take a file past 1,000 lines or grow one already over, which holds bytes back until
          disk/fat.asm, driver.asm and runtime.asm are split (D-FILESIZE).
        ✅ FOUND AFTER THE PUSH (2026-12-07, by tiers-md-check): the first run dropped the comment of every unlabelled
        jump it removed (20 of them, four the BDOS canonical-entry lines docs/tier-status.md reads: $456F FCLOSE and
        $461D FMAKE fell to "no BDOS function named") and left six comment continuations behind when their block moved.
        Restored by hand, every ROM byte-identical. tools/placer.py now keeps a dropped jump's comment whether or not
        it is labelled, and a block's lines run over the indented comment lines after its last instruction. With
        that, `--plan` finds one more join (+3 B, 210 B free): not applied.
        Not yet: the 45 joins that do not fit; JP -> JR pulls beyond adjacency; topic order (D-KERNELTOPIC) -- the
        placer moves by bytes, not by topic.
      ➡️ **STEP 3: ONE SPACE SCOUT over all images' traces**, replacing the per-slice reinventions (jr_mapper, clone_scout,
        promote_scout, the instruction-pair grep, ad-hoc pad scanners, a Sonnet search): ranked by bytes saved --
        `jp`->`jr`; tail merges; `call x / ret` -> `jp x`; repeated 2-3 instruction sequences worth a helper (count x
        saving, EXCLUDING `*-body.inc` shared with sub/); duplicate spans within and ACROSS images; veneer->body at the
        pin (step 2's finding); and DATA (text and tables -- sub's math tables, disk's dke_txt / choice_txt /
        bdos_tab), which no instruction-level scout sees. Each candidate emits an anchored edit; the rest of the image
        must stay byte-identical except the expected shift.

      🧭 **CONSIDERATIONS FOR AN EXTERNAL PLACER (for re-consideration; nothing decided):**
      - **What pasmo can do (tested 2026-12-05, a scratch file):** one image from blocks at OUT-OF-ORDER `org`s -- gaps
        zero-filled, jumps resolved across blocks, a hard error on an out-of-range `jr`. So pasmo is a usable LINKER if
        something hands it addresses.
      - **What pasmo does silently (recorded):** overlapping `org`s OVERWRITE with rc 0 (tested); a negative `ds` is a
        warning, exit 0 (the overflow is not an error); an empty image with rc 0; under 0.5.3 (Debian / Ubuntu, CI) an
        `equ` alias of a LATER label assembles as 0; no IFDEF / `--equ` (0.5.3); a recorded flake. Each cost an external
        check -- part of why the gates are heavy (links to D-TESTSTRATEGY).
      - **Design A (preferred so far): the placer writes ADDRESSES, not code.** Each movable block gets `org PLACE_<name>`;
        a generated, COMMITTED `layout.inc` holds the addresses; the tool loops assemble -> block sizes from the trace ->
        pack into the holes between pins -> write layout.inc -> assemble -> verify (refuse overlap; refuse size drift;
        fixpoint, since `jp`->`jr` changes sizes). Gains: freeing a byte anywhere makes it usable everywhere; a fix
        touches its routine + layout.inc, never five other files; source stays in LOGICAL order.
      - **C-BIOS (Joost):** C-BIOS builds with pasmo (`Z80_ASSEMBLER?=pasmo`, sjasm optional). What is ported must be
        plain, readable source upstream can take, with no tool of ours in their build. Design A qualifies: `org` + a
        committed layout.inc assembles anywhere; the placer is only needed when sizes change. A pasmo FORK with new
        directives, a preprocessor the build depends on, or another assembler would make every port a translation.
      - **Constraints the packer must take as INPUT (each bit us before):** pins (fixed entries); fall-through chains stay
        contiguous; `jr` reach; address-dependent code -- fmt_off's loop tests a pointer's LOW BYTE for equality,
        field.asm's `ds 256 - (low $)` alignment, same-page assumptions; the region a block may live in (main's low
        region vs page 1 -- ONE budget, include order decides today; sub page 0 vs page 1 tenants; dead windows like the
        FDC's $7F80..$7FBF); blocks shared by two images through `*-body.inc`.
      - **Risks:** `org` noise in the source; a block boundary that is wrong is a silent wrong jump target (fall-through
        must be explicit -- verify every block ends in a terminator); readability of "where does X live" moves into a
        generated map, which must be easy to read; the audits / z80flow / sym tools must keep working on the new
        shape; byte-identical proof is lost on every repack (the knives / gates must then carry it).
      - **Alternatives weighed:** (B) an assembler with free sections (WLA-DX's FREE sections pack automatically;
        z88dk z80asm and SDCC's sdas / sdld link) -- mature, but every audit / z80flow / sym tool rebased, and C-BIOS
        incompatible. (C) a pasmo fork -- only a STRICT mode is worth having (negative `ds` and overlapping `org` as hard
        errors; upstreamable), and even that can be a ~20-line check over the trace instead. (D) status quo + the step-3
        scout: keeps the moving labour.
      - **Pro/con study, pasmo vs an assembler with a linker (2026-12-07):** [decision-assembler-linker.md](../../docs/decision-assembler-linker.md)
        -- only WLA-DX places code around pins by itself; the study recommends design A.
      - **What a placer can NOT do:** create bytes. Step 1 says the disk ROM's whole free space is 65 B.

      🧭 **JOOST'S QUESTION -- EMBRACE THE PINS INSTEAD OF WORKING AROUND THEM? (for re-consideration)**
      - The idea: a pinned address is where a routine STARTS on the reference; so let the region from pin N to pin N+1
        hold pin N's own routine and its private helpers, body at the pin, no veneer. The layout then means something
        ("what lives near $4392 is FREN"), moves become rare, and each region's pad is that routine's own slack.
      - For it: the pin measurement above -- 50 of the disk ROM's 72 pins are a 3 B `jp` veneer, up to ~150 B, more than double
        all its free room; the body-at-the-pin saves the veneer wherever the body (or its head + a tail jump that is
        cheaper) fits before the next pin; locality also turns `jp`s into `jr`s; and it is how a hand-built ROM with
        published entries is naturally laid out.
      - Against / open: our routine for an entry is a different size from the reference's, so some regions are too
        small for theirs (then the head sits at the pin and jumps on -- no saving) and others are too big (the slack
        is room for UNRELATED code, which is today's mess again); several of our pins are ours, not entries (region
        boundaries kept for diff stability -- each needs classifying: an ENTRY software calls vs a wall of our own,
        which could go); helpers shared by several entries still need a home.
      - ⚠️ CLEAN ROOM: we know the pinned ADDRESSES (published / measured entries); embracing them must never become
        "lay our code out like theirs" by learning what the reference keeps between entries -- addresses only, our own
        routine order.
      - 🧭 **JOOST 2026-12-05 -- A REQUIREMENT FOR ANY PACKING TOOL:** "I think if we eventually make that packing tool,
        it definitely should keep this in mind" -- the placer treats each entry pin + its own body as the anchor of
        its region (body at the pin, no veneer, where it fits) and places only what is left.
      - It COMBINES with design A rather than replacing it: pins + their bodies are fixed anchors; the placer only
        places what is left (shared helpers), into each region's slack.
      - First measure (part of step 2): per pin -- entry or our wall; veneer or body; the body's size vs the room to the
        next pin; who else calls the body.
      🛑 **"PARK IT, CARVE SOMEWHERE ELSE" (Joost 2026-09-15, D-VERBPART rung 3) -- moved here from docs/roadmap.md
      2026-12-05 (Joost: "yes move park it"). The ruling stands; the byte figures in it are 2026-09-15's and have rotted.**
      *(from TODO.md@12f23e9d:4316-4369)*

      🛑 **JOOST RULED 2026-09-15, VERBATIM: *"Park it — carve somewhere else"*.**
      **RUNG 3 IS PARKED.** The approval he gave earlier the same day was against
      **256 B**; 36 B does not justify a relocation slice plus its verification cost
      (full `kwknife.py --all` AND `--allfn`, `diskbasic-acceptance` 34/34, `bdos`, the
      loader path, `nodisk-acceptance`). ⛔ **NO BYTES MOVE, AND RUNGS 3, 3b AND 4 DO
      NOT RE-OPEN WITHOUT A NEW RULING.**

      📍 **WHERE TO CARVE INSTEAD, cheapest first**: Route D (`jp`→`jr`,
      [`scratchpad/jr_mapper.py`](../../scratchpad/jr_mapper.py)), which **RENEWS ON EVERY
      INSERTION** and has had bytes added to `files.asm` and `sub/playparse.asm` since
      it last ran; then the INSTRUCTION-PAIR ngram sweep, worth 113 B the one time it
      ran because it sees what a label-BLOCK scan cannot; then ruling 5's sub-ROM carve (the PLACEMENT ruling at the end of this item)
      for tape LAST (`cload.asm` is 864 B against sub p0's 505 B and p1's 87 B on
      2026-09-15, so it fits neither island until the sub ROM itself is carved — which
      is the order Joost already set). ⛔ **PROMOTION IS MEASURED SHUT**: the low region
      had **0 B** free on 2026-09-15 and page 1 and low share ONE budget.
      📍 **PLACEMENT (Joost 2026-09-15, ruling 5 of five; moved here from TODO.md 2026-12-05).** Its disk half follows
      from the disk-ROM goal (reference-compatible within 16 KB; docs/roadmap.md, Charter); its TAPE half -- tape code
      a sub-ROM candidate -- is a placement consideration for this item. Verbatim:
      5. 📍 **PLACEMENT (Joost, same message): DISK CODE BELONGS IN THE DISK ROM as
         much as possible, and TAPE CODE IS A GOOD CANDIDATE FOR THE SUB ROM.** That is
         the lever the carve should pull first: `make basic-reloc` on 2026-09-15 reads
         **8 B free in main page 1 and 0 in the low region**, against **~8820 B free in
         `disk.rom` across 32 runs, largest usable hole 3182 B**, and 505 B in sub
         page 0. 🔴 **`ascii_save` IS ITSELF DISK CODE SITTING IN THE MAIN IMAGE** —
         the `SAVE",A"` tail this arc is about — so it is a migration candidate, not
         only a +3 B edit. Instruction-level shaving is the LAST resort, not the first.

      ⚠️ The byte figures above are 2026-09-15's and have rotted (the disk ROM has since filled); the RULE stands -- for today's room run `make basic-reloc`.
