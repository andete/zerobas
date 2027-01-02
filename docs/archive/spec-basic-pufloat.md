# D-PUSTAR — `PRINT USING`'s `**` asterisk fill

**Status:** shipped 2026-09-03. **Probe:** `probes/basic/basic_probe_pusing.py`.
**Knives:** `evidence/pustar_knives.py@75c35e018`.

The first of `PRINT USING`'s six missing format specifiers. D-PUSING found them
(header deferred to *"Phase-3 floats"*, which had arrived) and filed the item
unpriced; `probes/basic/basic_probe_pusing.py` then established the full contract —
**36 rows on which both references agree**, plus 3 carried as NO-ORACLE.

## 1. What `**` does, measured

| row | format · value | answer |
|---|---|---|
| `a.basic` | `"**##"` · 5 | `***5` |
| `a.neg` | `"**##"` · −5 | `**-5` |
| `a.full` | `"**##"` · 1234 | `1234` |

Two claims, not one: the asterisks are **consumed**, they still **count toward
the width** (`**##` is four wide), and the pad character becomes `*`. `a.full`
shows the width half alone — four digits in a four-wide field emit no padding at
all.

⚠️ **A lone `*` stays a literal**, as does a `*` at the end of the format. Only
the pair is a specifier.

## 2. Where the code went, and why it was affordable

Page 1 had **61 B** free when this started. It was affordable because
`basic/pu-render.inc` — the field scanner — is included **only** by
`overflow/printusing.asm`: it is a sub-ROM page-0 tenant, where 1962 B were free. So
recognition and width accounting cost sub-ROM bytes, and only the pad-character
choice touches page 1.

`PU_FLAGS` already existed with bits 0 and 1 in use, so the fill flag is **bit 2**
— no new RAM cell. It is cleared per field alongside the "wrapped" bit, because
both are per-field state.

**Cost: page 1 61 → 50 B; sub page 0 1962 → 1894 B.**

## 3. Knives — 2/2, and the asymmetry is the evidence

```
K-PS1  asterisks stop counting toward the width   moved a.basic a.neg a.dot a.full  PASS
K-PS2  pad with a space again (fill ignored)      moved a.basic a.neg a.dot         PASS
```

🎯 **`a.full` is what separates the two claims.** It emits no padding, so killing
the fill cannot touch it, while killing the width makes it overflow. Had both
arms moved the same rows, one of the two claims would be unproven.

⚠️ **Round 1 predicted both sets without `a.dot` and both arms read FAIL.**
`**#.##` exercises `**` perfectly well even though its `.` half is still
unimplemented, so killing either half changes that row too. The arms were right
and the prediction was short.

## 4. D-PUSIGN — `+` and `-`, six more rows

| row | format · value | answer |
|---|---|---|
| `p.lead` | `"+##"` · 5 | ` +5` |
| `p.leadneg` | `"+##"` · −5 | ` -5` |
| `p.trail` | `"##+"` · 5 | ` 5+` |
| `p.trailneg` | `"##+"` · −5 | ` 5-` |
| `n.pos` | `"##-"` · 5 | ` 5 ` |
| `n.neg` | `"##-"` · −5 | ` 5-` |

Three transformations, not one: **prepend** `+` (leading, positive), **append**
`+` or a *space* (trailing, positive), and **move** the leading `-` to the end
(trailing, negative) — where it stays `-` even when the specifier is `+`.
`p.leadneg` needs nothing at all: `pu_fmt_int` already wrote the `-` in front.

**Sited sub-side because of space, not structure.** It is pure RAM work over
`NUMBUF` and could equally live in `basic/printusing.asm` — but that is main
page 1, which had **50 B**, and the transformation is ~60. It became
`pu_sign_tenant`, page-0 index 15, whose closure holds trivially: no main-ROM
call at all. Main side pays 18 B for the flag test and the CALSLT.

**Cost: page 1 50 → 32 B; sub page 0 1894 → 1668 B.**

### 4.1 Knife — the rows that must NOT move are the claim

```
K-PG1  drop the leading `-` removal (append without moving)
       moved p.trailneg, n.neg   —   p.trail and n.pos unchanged   PASS
```

Had the trailing *positive* rows moved too, the arm would only have been saying
"trailing signs are implemented", which the six green rows already say. The
asymmetry is what shows the negative move is its own transformation.

## 5. 🔴 The plain `#` field is itself wrong — and my controls were too narrow to see it

Found 2026-09-03 while deciding whether `.` `,` `^^^^` were three slices or one.

| row | | vg8020 | cf3300 | zb |
|---|---|---|---|---|
| `c.max` | `"#######"` · 32767 | `  32767` | `  32767` | `  32767` ✅ |
| `c.negmax` | `"#######"` · −32768 | ` -32768` | ` -32768` | ` -32768` ✅ |
| `c.over16` | `"#######"` · 1234567 | `1234567` | `1234567` | **`      0`** |
| `c.round` | `"#####"` · 1.5 | `    2` | `    2` | **`    1`** |
| `c.round2` | `"#####"` · 2.5 | `    3` | `    3` | **`    2`** |

**None of these involves a specifier.** `pu_do_number` calls `eval` for a 16-bit
`DE` and formats it with `pu_fmt_int`, so the numeric field is **integer-only and
truncating**: a value past `int16` renders as `0` — a silent wrong answer — and a
fraction is chopped where both references **round half-up** (`1.5`→2, `2.5`→3;
the int16 boundaries themselves are exact on all three).

🎯 **AND THE CONTROLS ARE WHY IT HID.** `c.hash`, `c.neg` and `c.over` all used
**small integers**. They agreed, and I read that agreement as "the plain `#`
field is already right". A control only certifies the ground it stands on, and
all three stood on the same narrow patch.

### 5.1 What that reframes

`.` `,` and `^^^^` are **not three independent slices**. Each of them needs a
value rendered as text with a decimal point, an exponent, or grouping — which the
integer path cannot produce at all. They are **one slice**: *give `PRINT USING` a
float renderer*, and that renderer fixes `c.over16`, `c.round` and `c.round2` on
the way past.

That also explains a row already on the books: `m.big` (`"##,###,###"` · 1234567)
reads ` 0,` here. It was filed as a comma-grouping gap; it is really the same
int16 truncation.

### 5.2 The shape it has to take

Page 1 is at **32 B**, so the renderer cannot live there. The route the last two
slices established works here too, one level up:

* a **sub-ROM PAGE-1 tenant** — 1586 B free — which may call the main **low
  region** by absolute address (the rule `sub/circleparse.asm` already relies on,
  and which `D-DISKABI` re-confirmed for `disk.rom`);
* `flt_fmt` (`basic/float.asm`) is low-region, so the tenant can render the value
  to text and then place the point, group, or exponentiate it;
* MSX floats are **BCD**, so rounding the rendered *text* half-up is exact — no
  binary tie-breaking to reproduce. `c.round`/`c.round2` pin the direction.
* `flt_fmt` would need adding to `overflow/basic-resident-abi.inc`'s REQUIRED list —
  one entry, already ceiling-legal.

Main side then pays only a flag test and a CALSLT, as `D-PUSIGN` does.

## 6. ✅ D-PUNUM — the float renderer, and the `#` field is right now

`pu_num_tenant` (`overflow/punum.asm`), a sub-ROM **page-1** tenant — the first
`PRINT USING` tenant that is not pure RAM. It calls the main ROM's **own**
`flt_fmt` ($305E, low region) through the generated
`overflow/basic-resident-abi.inc`, so `PRINT USING` and `PRINT` cannot disagree about
what a number looks like, and a low-region shift cannot leave it calling a stale
address.

| row | was | now | ref |
|---|---|---|---|
| `c.over16` | `      0` | `1234567` | `1234567` ✅ |
| `c.round` | `    1` | `    2` | `    2` ✅ |
| `c.round2` | `    2` | `    3` | `    3` ✅ |
| `d.roundup` | ` 1.` | ` 2.` | ` 2.` ✅ |

**4 fixed, 0 broken.** The integer path stays for `FACTYP==2` — already correct
at both boundaries and cheaper — and everything else routes to the tenant.

🎯 **Rounding the rendered TEXT is exact here, and that is not a shortcut.** MSX
floats are BCD, so `flt_fmt`'s decimal output *is* the value: there is no binary
representation error to defeat and no tie-breaking to reproduce. `c.round` and
`c.round2` pin the direction as **half-up**, not banker's.

**Cost: page 1 32 → 12 B; sub page 1 1586 → 1480 B.**

### 6.1 Knife — and a scoring design fix

```
K-PN1  make the renderer TRUNCATE instead of rounding
       must-move  c.round, c.round2, d.roundup   -> yes
       must-hold  c.over16                       -> held      PASS
```

`c.over16` is the discriminator: `1234567` has no fraction, so rounding cannot
touch it — only *reaching the float path* can. Had it moved too, the arm would
merely have said "the tenant is wired up", which the four green rows already say.

⚠️ **The arm first read FAIL against an exact expected set**, because truncating
moves **every** fractional row — including the ten still waiting on `.`, which
are wrong before and after. That is the third exact-set arm this session to fail
on already-wrong rows shifting. The arm now scores the **discrimination**
(`must-move` ⊆ moved, `must-hold` ∩ moved = ∅) rather than an exact set, which is
a design fix and not a patched expectation.

## 7. Still open — and page 1 is at 12 B

`.` `,` `^^^^`. **Nine of the divergent rows are now closed**; what remains needs
the decimal point, and `p.dot` / `n.dot` / `a.dot` stay divergent until `.` lands
— each of those combines a shipped specifier with `.`, so they will fall out of
that slice rather than needing new sign or fill work.

🔴 **PAGE 1 IS AT 12 B** (2026-09-03, after D-PUNUM). That is not "tight", it is
**spent**: the next slice cannot add main-side code at all.

`.` `,` `^^^^` all now have their renderer — `pu_num_tenant` already produces the
digits and can take a decimal count, a grouping flag and an exponent form without
main-side growth, since the flags travel in `PU_FLAGS` and the result in `NUMBUF`.
What each still needs main-side is **nothing**, if the scanner sets the flag and
the tenant reads it. That is the shape to keep.

⚠️ **But anything that does need main-side bytes is blocked until page 1 is
carved.** The classic routes are recorded as exhausted (dup-span 4 B, page-0
eviction closed to printing verbs, `jp`→`jr` fully banked), so the route is more
eviction — `pu_do_number`'s pad/emit tail is the obvious candidate, and it is
pure `pchar` work.


## 9. 🔴 D-PUDOT attempted and REVERTED — what the attempt established

`.` was implemented end to end (scanner recognition + `PU_DEC`, a rewritten
renderer taking a decimal count, and the main-side routing for an integer with a
`##.##` format) and then **backed out**. The tree is unchanged apart from one
real bug the attempt exposed (§9.2).

**Why it was reverted, not debugged further:**

* the decimal path **crashed the fixture** on every `d.*`, `e.*` and `.dot` row —
  the probe read the harness's own `ERR` line back, which is what a corrupted
  return or a runaway loop looks like from outside;
* it **broke a row that was previously correct**: `d.roundup` (`"##."` · 1.5)
  went from ` 2.` to `  2`. A `.` with **zero** places still prints the point, and
  the renderer returned early on `PU_DEC == 0`;
* and it left page 1 at **2 B**. Debugging a carry-and-shift rewrite with two
  bytes of headroom is not a position to work from.

**What the attempt did establish, and it is worth keeping:**

* The main-side cost is **16 B** and lands page 1 at 2 B — measured, not
  estimated. `.` is therefore **blocked on evicting `pu_do_number`'s pad/emit
  tail**, not merely tight.
* The renderer wants the digits built **contiguously** with the point inserted
  last, so rounding is one carry walk over one array. That part of the design
  survives; the implementation of the carry/shift is what was wrong.
* `"##."` — a point with **no** places — is a real case and prints the point.
* A format with an **empty integer part** (`.##`, row `d.lead`) never reaches the
  renderer at all: `ptf_num` only starts a numeric field on a `#`. That is a
  separate scanner entry point.

### 9.2 The bug the attempt exposed — `overflow/punum.asm` was not a build prerequisite

`make sub` reported *"nothing to be done"* after a full rewrite of the tenant,
and the sub-ROM wall did not move. **`overflow/punum.asm` was never added to
`OVF_PARTS`**, so `D-PUNUM` shipped with a latent staleness bug: an edit to that
file would not have triggered a rebuild, and `build/overflow.rom` would have gone
quietly stale.

The Makefile carries a memory link for exactly this shape —
`[[makefile-subparts-stale-tenant]]` — and **there is no gate for it**: nothing
in `tools/` cross-checks `OVF_PARTS` against the files `overflow/overflow.asm` actually
includes. That check is worth writing; it would have caught this at the moment
the file was added rather than one slice later.

⚠️ And the truncation that started the debugging was self-inflicted, for the
**second time today**: a `str.index('pu_num_tenant:')` matched the name inside
that routine's own comment header and cut the file there. Anchor on the label.

## 10. ✅ The `OVF_PARTS` gate — and it found three more

`make rom-parts-check` (`tools/check_rom_parts.py`), in the battery. It compares
each ROM's **transitive include closure** against the prerequisites its Makefile
rule actually has — the `*_PARTS` variable plus anything named on the target
line. A file in the closure but not in the prerequisites is *a rebuild that will
not happen*.

**Its first run found three more of exactly tonight's bug**, none of them mine:

| file | included by |
|---|---|
| `sub/lrsetst.asm` | `overflow/overflow.asm` |
| `sub/deffn.asm` | `overflow/overflow.asm` |
| `basic/pdfcb-body.inc` | `overflow/bload.asm` |

Each is a tenant whose edits would not have triggered a rebuild. All three are
now prerequisites; `disk.rom` was already clean.

🔴 **AND THE GATE'S OWN FIRST RUN WAS WRONG, CONFIDENTLY.** It reported **63**
missing files — because it parsed the Makefile line-at-a-time and `OVF_PARTS`
spans a dozen backslash-continued lines, so it saw only the first. A plausible
table from a misread input, in the very tool whose docstring is about that
failure. Continuations are joined before anything is parsed.

Both behaviours are tested, not assumed: a degenerate parse (zero includes) exits
**2** with nothing checked, and removing two entries from `OVF_PARTS` is caught
and exits **1**.

## 11. ✅ D-PUEMIT — the pad/emit tail evicted, and `.` is unblocked

§9 established that `.` is **blocked on evicting `pu_do_number`'s pad/emit tail**,
not merely tight. That eviction is done.

**Page 1: 18 → 42 B free** (sub page 0 1668 → 1590 B). `.`'s measured main-side
cost is 16 B, so it now fits with room rather than landing at 2 B.

⚠️ **A tenant cannot call `pchar` at all**, and that is the constraint that shapes
this. `pchar` reaches `CHPUT` in the **BIOS (page 0)** and itself lives in **main
page 1** — whichever island a tenant runs on, one of those two is switched out.
So `pu_emit_tenant` **buffers** into `DETOKBUF` and the resident stub drains it
through the real `print_string`, honouring `PRDEST` so `PRINT# USING`'s file form
is untouched. That is exactly the shape `pu_to_field` has always had, and reading
*why* it was written that way is what made this eviction possible at all rather
than a crash.

The length is **measured inside the tenant** rather than marshalled in, so there
is one less thing to keep in step across the CALSLT.

### 11.1 Proof: neutral, and both arms still live

* **Behaviour-neutral** — 0 of 44 probe rows moved.
* **Both branches of the evicted body are still exercised** — 8 rows reach the
  `%` overflow arm (`c.over`, `d.over`, `e.big`, `m.basic`, `m.big`, `m.dot`,
  `m.neg`, `m.small`) and 3 reach the `*` fill arm (`a.basic`, `a.dot`, `a.neg`).

The second fact is the one that is easy to skip. "Nothing moved" is equally what
evicting **dead** code looks like, and an eviction that quietly dropped the
overflow or fill behaviour would read identically on the first fact alone.
## 12. ✅ D-PUDOT — `.`, on the second attempt

`PRINT USING"##.##";1.5` is the specifier the whole slice was built toward.
§9 records the first attempt and its revert. This is the one that shipped.

    PRINT USING"##.##";1.5     refs ` 1.50`     was ` 1`
    PRINT USING"##.";1.5       refs `  2.`      was ` 2`
    PRINT USING"####.####";3.14159  refs `   3.1416`   was `    3`

**11 rows went green.** Divergent rows on this probe: **11 of 43**, all of them
now in the two families that have no code at all (`,` and `^^^^`) plus `d.lead`.

### 12.1 The model came before the assembly, and that is why it worked

§9's attempt was written straight into Z80 and crashed the fixture on every row.
The retry was written **in Python first** and checked against the eleven measured
values before a single instruction existed. Two corner cases the model settled on
paper — both of which the reverted attempt had wrong — are:

* **`##.` — a point with zero places — still prints the point** (` 2.`). The
  first attempt returned early when the place count was zero and lost it.
* **Rounding can grow the integer part**, moving the point one column right:
  `##.` with 9.5 is `10.`, `##.#` with 9.99 is `10.0`.

Those two carry-growth cases existed **only as model predictions**. They were
added to the probe as `d.grow` / `d.growfrac` and **both references confirmed
them** before the code was trusted — and they are also the only rows that can
witness knife K-PD2, so without them that arm would have been a designed no-op.

### 12.2 The design decision that removed the crash

Digits are built **contiguously**, with the decimal point **inserted last**.
Rounding is then one carry walk over one array with no point in the middle for
the carry to cross, and growth is a single `inc c` on the integer-digit count.

The other half is smaller and mattered more: **`DIGSTART` is recomputed, not
stacked**. It is `NUMBUF`, or `NUMBUF+1` when a `-` leads — cheaper to derive
than to carry, and deriving it deletes every unbalanced-stack path at once. The
reverted attempt pushed and popped it across three branches; that is what
crashed.

### 12.3 🔴 Eleven green rows hid a scanner bug that exactly one row could see

With `.` working, `n.dot` (`PRINT USING"##.##-";-1.5`) still printed `-1.50`
where both references say ` 1.50-`. The cause was in the code this slice added:
the scanner saved the field width with `push bc` and restored it with `pop bc`,
which preserves `B`, the width — **and also rewinds `C`, the scan cursor**. The
scanner then re-read the decimal `#`s instead of the character after them.

It is invisible on all eleven `d.*` rows, because a field the scanner re-enters
with no argument left simply behaves as a trailing literal. It is visible on
exactly one row in the set: the one where the character after the decimal part
is load-bearing. Counting straight into `PU_DEC` instead of borrowing `B` fixes
it, and `n.dot` went green with it — **12 rows, not 11**.

The lesson is not "use a different register". It is that **a family of rows that
all go green together can share a blind spot**, and the row that finds it is the
one whose format has something *after* the new syntax.

### 12.4 Knives — 6/6, and two of them are the interesting ones

| arm | plant | must move | must hold |
|---|---|---|---|
| K-PD1 | never round | `d.roundup` `d.grow` `d.growfrac` | `d.basic` `d.int` `c.over16` |
| K-PD2 | drop the carry's `inc c` | `d.grow` `d.growfrac` | `d.round` `d.roundup` `d.basic` |
| K-PD3 | re-plant §9's zero-places bug | `d.roundup` `d.grow` | `d.basic` `d.growfrac` |
| K-PD4 | skip the leading-zero emit | `d.leadzero` | `d.basic` `d.zero` |
| K-PD5 | stop counting places in the width | `d.basic` `d.wide` | `c.hash` `c.round` |
| K-PD6 | re-plant the §12.3 cursor rewind | `n.dot` | `d.basic` `d.wide` `d.roundup` `a.dot` `p.dot` |

**K-PD2 moved exactly `{d.grow, d.growfrac}`** and nothing else — the two rows
that were added for it. **K-PD1's must-hold is `d.basic`**: 1.5 at two places is
exact, so removing rounding must *not* touch the headline row; if it did, the arm
would only be saying "the renderer runs".

**K-PD4 answered a question the source could not.** It moves `d.leadzero`, which
means `flt_fmt` emits `.5`, not `0.5` — the leading-zero emit is load-bearing,
not defensive.

**K-PD6's must-hold list is the whole point**: five rows that exercise `.` and
cannot see the bug §12.3 describes.

### 12.5 🔴 The harness lost two runs to a plant that outlived its run

Both were killed from outside — once by `pkill`, once by a two-minute command
timeout — and **a `finally` does not survive `SIGTERM`**. Each left a plant in a
tracked source file, and the next run then read the planted file as its own
baseline: a knife measuring itself. Neither run printed anything wrong; the tell
was two live `KNIFE` markers in the tree.

The runner now writes the original to a **sidecar on disk** before planting and
restores from it at startup. The sidecar existing at all is the alarm — it means
a previous run did not finish. `atexit` and a `SIGTERM` handler cover the rest.

### 12.6 Still open

* **`d.lead`** — `.##` with an empty integer part. `ptf_num` only starts a
  numeric field on `#`, so a leading `.` is still scanned as a literal; it needs
  a second scanner entry point, not a renderer change.
* **`,`** (5 rows) and **`^^^^`** (5 rows) — no implementation yet. `^^^^`'s
  mantissa is already correct as of this slice; only the exponent is missing.

## 13. ✅ D-PUCOMMA — `,`, and a collision found while allocating its scratch byte

    PRINT USING"#,###";1234        refs `1,234`        was `%1234,`
    PRINT USING"##,###,###";1234567  refs ` 1,234,567`  was `%1234567,`
    PRINT USING"#,###.##";1234.5   refs `1,234.50`     was `%1235,`

**8 rows green on the first build.** The probe is now **6 divergent of 47**:
`d.lead` plus the five `^^^^` rows.

### 13.1 Three cases the original five rows could not answer

The comma family arrived as five rows, and none of them pinned *where a `,` may
legally sit* or *what the grouping rule actually is*. Three rows were measured
before any code was written:

| row | typed | both refs |
|---|---|---|
| `m.pos` | `USING"####,####";12345678` | `%12,345,678` |
| `m.trail` | `USING"##,";5` | `  5` |
| `m.lead` | `USING",##";5` | `, 5` |

🎯 **`m.pos` separates two rules that agree everywhere else.** Commas every three
digits **from the right**, versus commas **at the positions the format's own `,`
characters occupy**. Here they differ in *length*: every-three gives
`12,345,678` (10 characters) which **overflows** the 9-wide field and takes the
`%` prefix; format-positions gives `1234,5678` (9) which fits. The references say
`%12,345,678`, so the format's comma positions are **not** used — only the count
of them, for the width. `m.small` separates the same two rules more quietly.

`m.trail` says a **trailing** `,` is still part of the field: `##,` is *three*
wide, so the comma occupies a column even when no comma is printed. `m.lead` says
a **leading** one is a literal — and that needs no test in the scanner, because
`ptf_num` is only entered on a `#`, so the run has always started.

### 13.2 🔴 `PU_DEC` was aliasing `FMT_DESC`, and nothing could have caught it

Allocating a byte for `PU_COMMAS` meant reading the gap properly for the first
time. §12 put `PU_DEC` at `$EEFE` with the comment *"free byte in the same
`$EED6..$EEFF` gap"*. **That gap is full**: `PU_WP` ends at `$EEFC` and
`FMT_SEC` / `FMT_DESC` own `$EEFD..$EEFF`. `PU_DEC` was sitting on `FMT_DESC`'s
low byte.

**RAM has no gate** — `wall-assertion-check` covers ROM only — so this was
invisible, and the claim that made it invisible was a parenthesis in a comment
nobody could run.

Aliasing is *not* itself the defect: `tools/ram_map.py` reports **50
addresses already carrying more than one name**, and deliberate reuse is the
convention in this file. What was wrong was the **partner** and the **unstated
argument**. `PU_DEC` and `PU_COMMAS` now share `PU_WP`, where the exclusivity is
provable in one file against one flag: `PU_WP` is scratch for `pu_fmt_int`, and
`pu_fmt_int` is reached only when `PU_FLAGS` bits 6/7 are **both clear**, while
these two cells are written only by the scanner branches that **set** those bits.

And the argument is **measured, not asserted**: row `x.mixed` puts a plain field
and a `.` field in **one** format string — `PRINT USING"## ##.##";5;1.5` — which
is the statement that breaks first if the exclusion ever stops holding. It reads
` 5  1.50` on both references and here.

### 13.3 The renderer pass

Commas are inserted **after** rounding, so a carry that grows the integer part
regroups correctly, and **before** the point, so the point still lands at the
integer-digit count — which this pass widens by the commas it adds. The fraction
is shifted right unchanged first, then the integer digits are copied right-to-left
with a comma every three.

The group test is **`dec b` before the group count**, which is what keeps the
leftmost group from taking a leading comma: `123` stays `123`, not `,123`.

### 13.4 Knives — 4/4

| arm | plant | must move | must hold |
|---|---|---|---|
| K-PC1 | skip the comma pass | `m.basic` `m.big` `m.dot` `m.neg` `m.pos` | `m.small` `m.trail` `m.lead` `d.basic` |
| K-PC2 | consume `,` without widening | `m.basic` `m.small` | `d.basic` `c.hash` |
| K-PC3 | group in twos | `m.basic` `m.big` `m.dot` `m.pos` | `m.small` `m.trail` `d.basic` |
| K-PC4 | drop bit7 from the routing | `m.basic` `m.neg` | `d.basic` `m.dot` `m.small` `m.trail` `m.big` `m.pos` |

🎯 **K-PC4's must-hold list is the interesting half.** `m.small` and `m.trail`
render *identically* through the plain integer path — three digits need no comma,
and a trailing `,` prints none — and `m.dot` is a float, so it routes on bit 6
regardless. The arm therefore names exactly which rows are paying for the
renderer; if the must-holds moved, the routing change would be doing something
broader than the claim.

🔴 **I predicted K-PC4 wrong and the arm read FAIL on its first run.** I had
`m.big` and `m.pos` in the must-move set. They did not move, for a reason sitting
in the rows themselves: **1234567 and 12345678 are past int16**, so BASIC holds
them as floats and they reach the renderer on bit 6's path whatever bit 7 does.
The routing bit only decides for values that genuinely are integers, which in
this row set is exactly `m.basic` and `m.neg`. The code was right; the prediction
was not, and the fix was to the arm.

## 14. `^^^^` — the rule, fully pinned (characterisation; implementation next)

The last specifier family. **13 rows were measured before writing any code**, and
they changed the design three times — the five original `e.*` rows do not pin the
rule at all.

### 14.1 What the original five could not say

`##.##` yields ` 1.50E+00` — **one** mantissa integer digit — while `#.#` yields
`0.1E+04` — **zero**. Both "always one integer digit" and "one column is reserved
for the sign" fit those five rows. Eight more rows separate them:

| row | typed | both refs | what it settles |
|---|---|---|---|
| `e.wide` | `USING"###.##^^^^";1.5` | ` 15.00E-01` | digits = columns − 1, **not** always 1 |
| `e.negtight` | `USING"#.#^^^^";-1234` | `-.1E+04` | the lead column is the sign; `0` when positive with no integer digit |
| `e.round` | `USING"#.#^^^^";.0999` | `0.1E+00` | a rounding carry **bumps the exponent** |
| `e.car3` | `USING"##.##^^^";1.5` | ` 1.50^^^` | three carets are **literal** |
| `e.car5` | `USING"##.##^^^^^";1.5` | ` 1.50E+00^` | exactly **four** are consumed |
| `e.nodot` | `USING"##^^^^";1.5` | ` 2E+00` | no `.` is legal; places = 0 |
| `e.comma` | `USING"#,###.##^^^^";1234.5` | ` 1234.50E+00` | `,` is **not** grouped in exponent form |
| `e.sign` | `USING"+##.##^^^^";1.5` | `+15.00E-01` | a leading sign is just another column |
| `e.star` | `USING"**##.##^^^^";1.5` | `*150.00E-02` | so is the `**` pair |

### 14.2 🎯 One rule, after two special cases nearly got written

`e.sign` and `e.star` both looked like they needed their own clause — an explicit
sign "frees the reserved column", the `**` pair "adds two". They do not. Every
row above is explained by:

> **mantissa integer digits = (field columns before the point) − 1**

counting `#`, `,`, `**` and a leading sign alike. `e.comma` is the row that makes
this unmistakable: `#,###` is *five* columns, and the mantissa gets *four*
integer digits (` 1234.50E+00`) — while the comma itself is never printed.

And it needs **no new RAM**, which is the part that matters after §13.2: the
count is derivable from two cells that already exist,

    n = PU_W − 4 (the `E+dd`) − (1 + PU_DEC, if a point) − 1

verified against all seven format shapes above.

The smallest fields and the value 0 follow it too (`z.*` in basic_probe_pusing.py):

* the count can be 0 (`#`, `#.#`) or −1 (`.##`). Where no digit of the value goes, a `0` is printed: `#^^^^` with 5 is `0E+02`
  (0.05 × 10², rounded; the carry raises the exponent only), `.##^^^^` with 5 is `.05E+02`;
* `#.#` prints that `0` in the sign's column, so not for a negative value. `+.#` and `.#-` have no such column and print none;
* the value 0 has one digit before the point at most, and exponent 0: `**#^^^^` gives `**0E+00`.

### 14.3 `flt_fmt`'s text is not uniform, and the renderer parses it

The plan reads `flt_fmt`'s decimal text and shifts the point symbolically, so no
float scaling is needed. What that text actually looks like was measured too
(rows `f.big` / `f.small` / `f.frac`), because assuming a plain digit run would
have been wrong:

    PRINT 1.5E+10   ->  ` 15000000000 `   plain, eleven digits
    PRINT 1.5E-10   ->  ` 1.5E-10 `       already exponential
    PRINT .0999     ->  ` .0999 `         plain

So the parser must accept an `E±dd` suffix on its *input*. A **model of the whole
algorithm in those exact digit-string terms passes 11/11** against the measured
rows, including the carry that bumps the exponent.

### 14.4 Where the flag goes

`PU_FLAGS` is now full — bits 0–7 all mean something as of D-PUCOMMA. The
exponent flag goes in **`PU_TYPE` bit 2**: that cell holds 0–3 for the field
kind, and its numeric test is `PU_TYPE == 0`, so the test becomes `and $03`
(one byte) and `PU_TYPE = 4` still reads as numeric while the string dispatch's
`cp 1` / `cp 2` are untouched.

**Status: rule pinned and modelled, Z80 not yet written.** The 13 rows are in the
probe and divergent, which is the honest state — they are characterisation, not
regressions.

## 15. 🔴 D-PUBUF — PRINT USING was rendering into an 8-byte buffer

Found while sizing the `^^^^` renderer: **`NUMBUF` is eight bytes** (`$E0C0`),
and it is shared with `print.asm`, `list.asm` and `str-engine.asm`, so it cannot
simply be widened.

D-PUCOMMA already overran it. `USING"##,###,###";1234567` renders `1,234,567` —
**ten bytes with its terminator** — into eight, reaching `VALTYP` (`$E0C8`) and
`STRPTR` (`$E0C9`). That shipped, and stayed invisible because both cells are
rewritten by the next evaluation before anything reads them. **RAM has no gate**,
so nothing could have flagged it.

### 15.1 🎯 The witness was already in the row set, printing nothing

`e.huge` — `USING"##.##^^^^";1.5E+10` — renders `15000000000.00`, **fifteen bytes
with its terminator**. That reaches `PRDEST` (`$E0CB`), the cell `PRINT` reads to
choose its sink. The row's output was:

    e.huge     refs ' 1.50E+10'     zerobas ''

**Empty.** Not "wrong text" — *no output at all*, because the destination byte
had been overwritten. And an empty column reads like a row with nothing to say
rather than like the defect itself, which is exactly the failure mode
[an-unnamed-outcome-reads-as-no-outcome] names. The row had been sitting in the
probe as an unremarkable `^^^^` divergence.

After the fix the same row prints `%15000000000.00^^^^` — still wrong, because
`^^^^` is not implemented yet, but the machine is no longer writing over its own
print destination.

### 15.2 The fix

`PU_NUM` is a 32-byte buffer at `DETOKBUF + 256`. `DETOKBUF` is 1280 bytes and is
already the established PRINT USING scratch — D-PUEMIT builds the finished field
at `DETOKBUF + 0` — so the two are live at once and cannot collide: a field is
bounded by `PU_FMTMAX` (32), far below the 256-byte offset. 30 references across
`basic/printusing.asm`, `overflow/printusing.asm` and `overflow/punum.asm` were retargeted.

### 15.3 Knife — 1/1, and the plant reproduces the shipped ROM exactly

`K-PB1` points the render buffer back at `NUMBUF`. `e.huge` goes silent again and
the five short-field rows hold. The planted build's ROM hash is **byte-identical
to the pre-fix baseline**, which is what makes the arm a reproduction of the
shipped state rather than an approximation of it.

### 15.4 🔴 The 30-reference sweep broke `STR$`, and the battery caught it

Retargeting every `NUMBUF` in the three PRINT USING files went 92/97: `unit-test`,
`string-acceptance`, `graphics-acceptance` and three `lineerr` shards all red.

    "N="+STR$(5)   ->   b'N= \x00'      (want b'N= 5')

**`pu_fmt_int` is not a PRINT USING-private routine.** `basic/str-engine.asm`
calls it and then reads `NUMBUF` itself, so that buffer is part of **`STR$`'s**
contract as much as PRINT USING's. The sweep moved the writer and left that
reader behind — the shared-tail failure again, where a routine's name suggests
one owner and its callers say otherwise. The mechanical rule ("this file's
references") was applied correctly and still broke a different invariant.

The fix is to **decouple rather than chase readers**: `pu_fmt_int` keeps `NUMBUF`,
whose eight bytes are the right size for its output (`-32768` is seven with the
terminator), and `pu_do_number` copies the result across into `PU_NUM`. Only the
*renderer* — the path that can produce twelve characters — needs the wide buffer.
Twelve bytes of main page 1, and **0 of 64 probe rows move**, which is what says
the copy is equivalent rather than merely plausible.

## 16. ✅ D-PUEXP — `^^^^` ships, and `PRINT USING` is 46 of 47

    PRINT USING"##.##^^^^";1.5      refs ` 1.50E+00`   was ` 1.50^^^^`
    PRINT USING"#.#^^^^";1234       refs `0.1E+04`     was `%1234.0^^^^`
    PRINT USING"**##.##^^^^";1.5    refs `*150.00E-02` was `***1.50^^^^`

**All seventeen exponent rows are green.** The probe is **1 divergent of 47** —
only `d.lead`, the `.##` empty-integer-part case, which needs a scanner entry
point rather than a renderer change. The float specifier set (`**`, `+`/`-`,
`.`, `,`, `^^^^`) is complete.

### 16.1 Zero resident cost

§14 planned to put the exponent flag in `PU_TYPE` bit 2, at the price of one byte
in main page 1 plus about seven for routing. Main page 1 has **14 bytes**, so the
plan was affordable but tight. It turned out to be free:

* **`PU_FLAGS` bit 7 already means "this field needs the renderer, not
  `pu_fmt_int`"** and contributes no width of its own, so the scanner just sets
  it. Routing is untouched.
* **`PU_DEC` bit 7** carries the exponent marker itself. Places are bounded by
  `PU_FMTMAX`, so the bit is free — and the two readers that must not see it
  (the width accounting and the fixed-point places count) mask with `and $7F`.
  Both are sub-ROM, where bytes are not scarce.

The scanner clears `PU_DEC` at the *start of every field* now, because a stale
marker bit would make the next plain field exponential.

The whole 325-byte renderer landed in sub page 1, which went 1321 → 996 B.
**Main page 1 did not move.**

### 16.2 🔴 Two defects in the first build, and one of them lied convincingly

Thirteen of seventeen rows were green immediately. The four that were not came
from two causes:

**A scratch register that was the caller's value.** `n` was computed *before*
`call flt_fmt` and read out of `C` afterwards — and `BC` does not survive that
call. What makes it worth writing down is the shape of the failure: **one of the
two wrong answers was a plausible `0`**, so `e.round` passed on the *same format
string* (`#.#^^^^`) that `e.big` and `e.small` failed on. A row agreeing for the
wrong reason, on the same format as the rows that disagreed. The fix is to
compute `n` *after* the call — all of its inputs (`PU_W`, `PU_DEC`, `PU_FLAGS`)
are in RAM, so nothing needed to survive anything.

**A space is not "no sign".** The renderer wrote `' '` in the leading column for
a positive value. The fixed-point path writes *nothing*, and `pu_sign_tenant`
**prepends** its `+` rather than overwriting a blank — so `+##.##^^^^` overflowed
its own field (`%+ 15.00E-01`) and `**##.##^^^^` stopped filling. The rule is:
`-` when negative, `0` when there is no integer digit at all, and **nothing**
otherwise. The `0` of `0.1E+04` is not padding — with no integer digit it *is*
the column, which is exactly what `e.negtight`'s `-.1E+04` shows from the other
side.

### 16.3 Knives — 6/6

| arm | plant | must move | must hold |
|---|---|---|---|
| K-PX1 | exponent path unreachable | `e.basic` `e.big` `e.comma` `e.wide` `e.zero` | `e.car3` `d.basic` `m.basic` |
| K-PX2 | carets take no width | `e.basic` `e.wide` | `d.basic` `c.hash` |
| K-PX3 | drop the point's column from `n` | `e.basic` `e.comma` `e.wide` | `e.nodot` `d.basic` |
| K-PX4 | never write a leading column | `e.big` `e.small` | `e.basic` `e.wide` `e.negtight` `d.basic` |
| K-PX5 | don't force a zero value's exponent | `e.zero` | `e.basic` `e.big` `d.basic` |
| K-PX6 | a rounding carry doesn't bump the exponent | `e.round` | `e.basic` `e.big` `e.zero` |

**K-PX4 is a regression arm for a bug that existed in the draft**, and its
must-hold list carries `e.negtight`, where the leading character is real —
without that row the arm could not tell "never write a column" from "write the
right one". **K-PX5 and K-PX6 each move exactly one row.**

`e.car3` is the control that matters for K-PX1: three carets are literal, so it
must hold when the exponent path is removed entirely.

## 17. ✅ D-PULEAD — `.##`, and the probe closes at 0 divergent

    PRINT USING".##";.5     refs `.50`     was `. 1`
    PRINT USING".##";0      refs `.00`     was `. 0`
    PRINT USING".##";1.5    refs `%1.50`   was `. 2`

**All 67 agreeing rows match.** `PRINT USING`'s format-specifier surface —
`**`, `+`/`-`, `.`, `,`, `^^^^` and a leading `.` — is complete.

### 17.1 The zero belongs to the column, not to the value

`.##` prints `.50`; `#.##` prints `0.50`. The difference is one `#`, and the
naive reading — "a pure fraction gets a leading zero" — is wrong. Six rows were
measured before the fix:

| row | typed | both refs |
|---|---|---|
| `d.lead` | `USING".##";.5` | `.50` |
| `d.leadzer` | `USING".##";0` | `.00` |
| `d.leadover` | `USING".##";1.5` | `%1.50` |
| `d.leadneg` | `USING".##";-.5` | `%-.50` |
| `d.leadone` | `USING".#";.5` | `.5` |
| `d.leadrnd` | `USING".#";.25` | `.3` |

🎯 **`d.leadzer` is the row that shapes the code.** `flt_fmt` renders zero as
`" 0 "` — a real integer digit — so a field with no integer column would print
`%0.00` unless that digit is dropped. But `d.leadover` shows a digit that is
*really there* must be kept, and overflow the field. So the renderer drops a
**lone `0`** and nothing else, and `d.leadover`/`d.leadneg` are the rows that
stop that from becoming "drop the integer part".

The scanner side is small: a `.` starts a numeric field when a `#` follows (a
bare `.` stays literal), and `ptf_num` already copes with a zero-length `#` run —
it falls straight through to the decimal scan, and the width comes out
`1 + places`. The field is marked as having no integer column only when the run
was empty *and* neither `**` nor a sign has already claimed one.

### 17.2 Knives — 4/4, and one guards a consequence rather than a feature

| arm | plant | must move | must hold |
|---|---|---|---|
| K-PL1 | no field on a leading `.` | `d.lead` `d.leadone` `d.leadzer` | `d.leadzero` `d.basic` `c.hash` |
| K-PL2 | don't mark "no integer column" | `d.lead` `d.leadzer` | `d.leadzero` `d.basic` `d.leadover` |
| K-PL3 | keep `flt_fmt`'s lone `0` | `d.leadzer` | `d.leadover` `d.leadzero` `d.basic` |
| K-PL4 | widen the places mask back to `$7F` | `d.lead` `d.leadzer` | `d.basic` `d.wide` `c.hash` |

**K-PL4 guards a consequence.** Claiming `PU_DEC` bit 6 for this slice made every
existing `and $7F` on that cell wrong — three of them, across two files — because
places would then read as 64 + places. Nothing about the `.##` rows says "check
the mask"; the arm exists because the change that enabled those rows silently
moved a boundary somewhere else.

**K-PL2 and K-PL3 separate two things that look like one**: whether the *format*
has an integer column, and whether `flt_fmt` happened to produce a digit for it.
`.##` with `.5` has neither; `.##` with `0` has the second and not the first, and
`d.leadzer` is the row that tells them apart.

### 17.3 🔴 K-PL3 read FAIL on its first run and the code was fine

The plant inverted `jr z,pnt_dropz` to `jr nz`, which does not "keep the lone
zero" — it drops every **non**-zero digit, so `d.leadover` lost its `1` and the
must-hold list fired exactly as it should. Suppressing a branch means **removing**
it, not reversing it. That is the second arm this session whose prediction was
wrong while the code under it was right (K-PC4 was the first), and in both cases
the must-hold list is what said so rather than the must-move list.

## 18. ✅ D-PUGATE — the probe is a gate now, and the coverage moved before the item did

Sixty-seven rows at 0 divergent, protected by nothing. The probe — then a
scratchpad file, now [`probes/basic/basic_probe_pusing.py`](../../probes/basic/basic_probe_pusing.py) —
**printed divergences and exited 0** — one of exactly the class the D-FILEDROT
item names — and the only thing watching it was `filed_row_sweep.py`, which walks
**open** `- [ ]` items (`open_items()`).

🎯 **So closing the `PRINT USING` item would itself have removed the coverage.**
Ticking the box drops the probe out of the sweep's corpus, and there was no
acceptance gate underneath. The order matters and it is the whole point of this
slice: `make pusing-acceptance` landed **first**, and the item was closed after.

### 18.1 The gate scores zerobas against pinned reference answers

A gate runs with the refcache **off** — a gate measures, it never replays. Booting
both references for 67 rows is ~140 extra boots, so the gate boots **zerobas
only** and scores it against an `EXPECT` table.

Pins rot, so they are never hand-typed:

* `--refresh` re-measures both references and rewrites the `EXPECT` block in the
  file itself.
* the plain run still boots all three sides and scores the references against
  each other, which is what says a pin is still the right answer.
* `EXPECT` omits the three `NO_ORACLE` rows entirely — where the references
  disagree there is nothing to hold zerobas to, and the survey prints them.

**A vanished row is checked separately.** The scoring loop walks `CASES`, so a row
deleted from the table is a row that cannot fail; the gate compares `set(EXPECT)`
against the case labels and reports `PINNED ROW(S) NO LONGER IN THE CASE TABLE`.

🔴 **The `--refresh` writer was wrong on its first use.** `run()` returns a
`repr()` — deliberately, so a leading space survives the readout — and writing it
bare dropped one quote layer, so every pin mismatched by exactly its quotes. The
gate printed **"divergent 67"**: a formatting fault wearing the costume of a total
regression.

### 18.2 It costs 35.8 s, and that is why it was mutation-swept

67 rows with the refcache off, in **35.8 s** solo (**114 s** as a battery unit,
under J=8 contention — still well under the ~400 s tent-pole) — cheaper than most
acceptance units,
because the probe's boot and step budgets are **emulated** seconds and openMSX
runs well above real time. That is an explanation, not a measurement, and a gate
that is suspiciously cheap is exactly the kind that turns out not to measure.

`evidence/pugate_blindness.py@75c35e018` breaks the ROM four ways and requires the gate to
notice each:

| mutant | plant | gate |
|---|---|---|
| M1 | never round in the fixed-point renderer | RED |
| M2 | no commas | RED |
| M3 | exponent path unreachable | RED |
| M4 | drop the `**` fill width | RED |
| M0 | **control:** a comment-only edit | GREEN, ROM byte-identical |

**M0 is the arm that matters.** If the gate reddened for it too, it would be
reacting to the tree having been touched rather than to the machine's behaviour,
and the four successes would mean nothing. **5/5.**

### 18.3 🔴 `52 agreeing rows` was quoted, not read

§17, the TODO entry and D-PULEAD's commit message all say **52**. The measured
figure was **67** — `references agree on 67 row(s)`, in the same run the section
was written from. The conclusion (0 divergent, all specifiers complete) is
unchanged, but the count is the kind of thing a later reader quotes, and quoting
a count instead of running it is the failure `TODO.md`'s own header warns about.
The prose is corrected here and in `TODO.md`; the commit message stands as
written.
