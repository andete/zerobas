# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause

"""audit_citations.py — the mechanical half of the clean-room paper-trail audit.

This is not the whole audit. It mechanizes the cheap, bounded checks that
docs/clean-room-audit.md calls "the precondition that keeps paper trail cheap"
plus the forbidden-source scan, so they cannot lapse between the manual passes.
It does not make the one judgement call the audit doc reserves for a human: "is
this probe genuinely black-box?". A green run means the citation scaffolding is
intact and no forbidden-source line slipped in unattested; it does not certify
provenance.

Gating checks (a finding => exit 1):

  1. Forbidden-source scan — every line naming a forbidden derivation method
     (disassembly, byte-copying, reverse-engineering, the Red Book) must sit in
     a negation/attestation context ("nothing is derived from ... disassembly").
     A forbidden token used affirmatively is the highest-severity finding.
     "byte-identical" is not forbidden: producing output byte-identical to an
     oracle by observing it (e.g. our GETDPB vs the CF-3300) is the clean-room
     result, the opposite of a byte-copy. A qualified "byte" is a unit, not a
     method name (see the pattern). The rule has a self-test table that must
     keep classifying correctly; a misclassification exits 2, not 1.

  2. Per-file clean-room attestation — every scanned .asm/.inc must declare its
     clean-room basis in its header block (a "no disassembly" / "clean-room"
     statement, or a pointer to its PROVENANCE.md basis).

  4. Private-reference scan — a public finding must resolve to a public artifact.
     A citation that dead-ends in the private workbench (`msx-preservation`,
     "private workbench") breaks the chain for any public auditor. Scanned across
     every provenance-bearing file: the asm, the component PROVENANCE.md, and the
     probe sources (.py and the harness's .asm fixtures), not the docs/ narrative
     (a pointer to a private investigation note is acceptable there) and not the
     boundary-policy files (PUBLISHING.md etc.).

  5. Decoded-listing scan — a run of consecutive `<address>  <mnemonic>` lines is
     a rendered instruction listing. Check 1 cannot see this class: a decoded
     listing contains none of its vocabulary, and the prose around the one the
     project shipped said "byte-identical", which check 1 exempts. Repo-wide
     (prose and asm comments). Allowlisted entries are content-anchored and must
     keep matching; see the allowlist file.

  6. Hex-dump-row scan — a run of consecutive 8-hex-character groups (not all
     identical) is a hex dump of somebody's binary. Deliberately narrow, and
     deliberately not named "raw opcode bytes": docs/spec-audit-citations-bytes.md
     measures that the general raw-byte class is undecidable from text. An
     offender and its hand-reviewed replacement carry the same bytes on the same
     line (§2.2), and the rule forbids proprietary bytes "read as anything other
     than an oracle", which turns on the provenance of the reading, which no text
     scanner can see (§2.4). Every variant that catches the class fires on
     393-1326 honest lines of our own. What is decidable is the dump row: 0 hits
     over the whole tree and all 979 commits, except the one commit range where
     a 16-byte dump of a proprietary loader lived. Recall against the class is 1
     of 20 and the check says so; the rest is the human full-verify's job.

Advisory check (reported, does not affect exit code):

  3. Section-citation presence — disk.asm uses inline `; --- name (§cite) ---`
     section headers; basic/tape instead cite per-feature PROVENANCE.md sections,
     so this convention is disk-only (measured: the same rule over basic + sub
     would report 348 headers against disk's 3). Headers here without an inline
     citation are surfaced as review candidates for the human auditor (some, e.g.
     the ROM skeleton / padding, legitimately have no provenance), not failures.
     The finding is advisory; the set is pinned by citations-advisory-allow.txt,
     and a set that no longer matches what was triaged exits 2. See
     docs/spec-audit-citations-review.md.

Exit status: 0 = clean, 1 = gating findings, 2 = the instrument is not working
(usage/IO error, the rule self-test misclassifying, or a scan list that has
collapsed below its floor). 1 says the tree regressed, 2 says nothing below it
was measured at all.

Usage:
  python3 tools/audit_citations.py [target ...]   # default: disk basic tape
"""

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _glob(*specs) -> list[str]:
    out = set()
    for d, pat in specs:
        out.update(str(p.relative_to(ROOT)) for p in (ROOT / d).glob(pat))
    return sorted(out)


# Component -> the source files that carry clean-room-bearing assembly.
#
# The scan list is the denominator: a glob that matches too little reads exactly
# like a cleaner tree, which is why MIN_FILES below is a hard error and not a
# warning.
TARGETS = {
    # disk.asm is split into included parts; the citations live in the parts, so
    # scan all of them.
    "disk": _glob(("disk", "*.asm"), ("disk", "*.inc")),
    # "basic" is the whole shipped BASIC deliverable: the main ROM, the shared
    # bodies assembled into both images, and the sub-ROM (which is the BASIC
    # sub-ROM, so it belongs to this target rather than one of its own).
    "basic": _glob(("basic", "*.asm"), ("basic", "*.inc"),
                   ("sub", "*.asm"), ("sub", "*.inc")),
    "tape": ["tape/tape.asm"],
}
# Components whose section headers carry inline citations (advisory check 3).
INLINE_CITE_TARGETS = {"disk"}

# Vacuity floor. A glob that stops matching (a renamed directory, a moved tree, a
# typo) produces fewer findings, i.e. it reads as success. These are hard minima,
# under the current counts (8 / 107 / 1) so ordinary file churn does not trip
# them; a collapsed list exits 2.
MIN_FILES = {"disk": 6, "basic": 100, "tape": 1}

# --- check 4: private-reference scan (the public/provenance line) ---------------
# A public finding must resolve to a public artifact, so a citation that dead-ends
# in the private workbench (`msx-preservation`) is a break. Scan the provenance-
# bearing files only: the asm, the component PROVENANCE.md and the probe sources.
# Not the docs/ narrative (a pointer to a private investigation note is fine
# there) and not the boundary-policy files (PUBLISHING.md / probes/README.md),
# whose job is to describe the split.
PRIVATE_REF = re.compile(r"private[- ]?workbench|msx-preservation|\(private\)", re.I)


def provenance_files(target: str) -> list[str]:
    """asm + component PROVENANCE.md + probe sources — every place a provenance
    claim is asserted, so every place a private-only citation is a break.

    Probe sources include the harness's own .asm fixtures. They are not shipped
    source, so they are outside checks 1-2 (the per-file attestation convention
    is for the deliverable), but a citation asserted in one breaks the chain like
    one in a .py, so they are inside check 4."""
    files = list(TARGETS[target])
    prov = ROOT / target / "PROVENANCE.md"
    if prov.exists():
        files.append(str(prov.relative_to(ROOT)))
    files += sorted(str(p.relative_to(ROOT))
                    for p in (ROOT / "probes" / target).glob("*.py"))
    files += sorted(str(p.relative_to(ROOT))
                    for p in (ROOT / "probes" / target).rglob("*.asm"))
    return files

# --- check 1: forbidden-source vocabulary --------------------------------------
# Verbs/nouns of a forbidden derivation method. "byte-identical" is excluded on
# purpose: it names the legitimate oracle-match outcome, not a copy.
#
# The lookbehind on "byte" is load-bearing. Every false positive the check ever
# produced was "<size>-byte copy" ("a 65536-byte copy that sprayed the RAM map",
# "record/byte copy loop", "target := source (18-byte copy)"): there "byte" is
# bound to what precedes it, so it is a unit and "copy" is the ordinary noun. The
# forbidden compound is "byte-copy" with nothing in front of it. Rewording the
# prose costs a tax per instance forever; teaching the rule is one lookbehind.
FORBIDDEN = re.compile(
    r"disassembl|(?<![\w/-])byte[- ]?cop|reverse[- ]?engineer|red[- ]?book", re.I,
)
# A forbidden token is OK iff its sentence is a negation/attestation. Look at the
# matched line plus the two preceding lines (sentences wrap across comment lines,
# e.g. "Nothing is derived from any ... / disassembly.").
NEGATION = re.compile(
    r"\b(no|not|nothing|never|none|without|neither|nor|forbidden|instead|"
    r"rather than|avoid|free of|clean[- ]?room)\b|n't|✗|✘",
    re.I,
)


def forbidden_hit(lines, i):
    """Check 1's whole decision for line i: the matched token, or None.

    Shared with the self-test so it exercises the same code path as the sweep."""
    m = FORBIDDEN.search(lines[i])
    if not m:
        return None
    window = " ".join(lines[max(0, i - 2): i + 1])
    return None if NEGATION.search(window) else m.group(0)


# The control. A gate whose green state is "found nothing affirmative" cannot tell
# a clean tree from a broken pattern, so the rule is pinned to a table it must
# keep classifying correctly. The False rows are the real false positives plus the
# legitimate oracle outcome; the True rows are the forms that must stay caught. A
# miss exits 2: the instrument is not working, which differs from "the tree
# regressed".
RULE_SELFTEST = [
    ("; derived by byte-copy of the reference DPB table",            True),
    ("; this table is a byte copy of the reference ROM",             True),
    ("; values bytecopied out of the Red Book listing",              True),
    ("; produced by disassembly of a proprietary binary",            True),
    ("; reverse-engineered from the CF-3300 kernel",                 True),
    ("; an independent 34-byte copy of the same body",               False),
    ("; record/byte copy loop, unchanged since M21b",                False),
    ("; a 65536-byte copy that sprayed the whole RAM map",           False),
    ("; target := source (18-byte copy)",                            False),
    ("; our GETDPB output is byte-identical to the CF-3300's",       False),
]


def selftest_failures():
    """Rows of RULE_SELFTEST that the rule classifies wrongly."""
    bad = []
    for text, want in RULE_SELFTEST:
        got = forbidden_hit([text], 0) is not None
        if got != want:
            bad.append((text, want, got))
    return bad

# --- check 2: per-file attestation ---------------------------------------------
ATTESTATION = re.compile(
    r"clean[- ]?room|no\s+disass|nothing is derived|no value is taken|"
    r"not derived from|own[- ]?design|provenance",
    re.I,
)

def header_block(lines):
    """The file's own header comment block: the contiguous run of comment lines
    that follows the copyright/SPDX preamble.

    The block is measured exactly, not cut at a fixed line count: a header longer
    than any fixed window is ordinary in this tree (one is 153 lines), and a
    window would report a properly worded attestation past it as missing."""
    i = 0
    while i < len(lines) and (lines[i].startswith(";") and
                              ("Copyright" in lines[i] or "SPDX" in lines[i])):
        i += 1
    while i < len(lines) and not lines[i].startswith(";"):
        i += 1
    start = i
    while i < len(lines) and lines[i].startswith(";"):
        i += 1
    return "\n".join(lines[start:i])

# --- check 5: decoded-instruction listings --------------------------------------
# --- check 5: decoded-instruction listings --------------------------------------
# Check 1 is structurally blind to this class. Measured over the project's
# provenance record (docs/spec-audit-citations-docs.md §2.1): every recorded
# decoded-code breach contains zero forbidden-vocabulary tokens (an address column
# plus mnemonics names no method), so check 1's recall on the class is 0 of 4, and
# the prose around the one shipped said "byte-identical", which check 1 exempts.
# Widening check 1 to docs/ was measured and declined: 0 recall, 26 affirmative
# false positives over 278 files, 16 of them inside the three documents that
# define and record the clean-room policy.
#
# What is decidable is the shape. A run of consecutive `<addr>  <mnemonic>` lines
# is a rendered listing whatever it says, and over all 978 commits the shape
# appears in exactly three files: twice a genuine breach, once an admissible peer
# source. The inline variant ("$0246: LD A,($F340) / AND A / CALL Z,$0317") is not
# decidable and is a stated coverage limit: every threshold that catches any of it
# also fires on hand-reviewed prose and on 25-464 honest lines of our own.
#
# The threshold of 2 is the remediation rubric: single call/branch targets stay
# allowed, multi-instruction bodies do not. Two is a multi-instruction body.
LISTING_MNEM = (
    r"ld|ldir|lddr|ldi|ldd|jp|jr|call|ret|reti|retn|push|pop|inc|dec|add|adc|"
    r"sub|sbc|and|or|xor|cp|cpir|cpdr|cpi|cpd|rst|ex|exx|out|in|bit|set|res|"
    r"rlc|rrc|rla|rra|rlca|rrca|rl|rr|sla|sra|srl|neg|cpl|scf|ccf|daa|djnz|im|"
    r"rrd|rld|ini|ind|outi|otir|nop|halt|di|ei"
)
# An address column, then a mnemonic. The prefix class absorbs indentation, the
# markdown a listing is usually pasted inside, and the comment leaders `; # //`.
# The comment leaders are load-bearing: without them the rule cannot see a listing
# in an .asm comment, the half of the corpus that justified the check. Measured
# over all 692 files, adding them produced one more finding, and it is genuine.
LISTING_LINE = re.compile(
    rf"^[\s>|*`;#/]*\$?[0-9A-Fa-f]{{4}}[:.]?\s+({LISTING_MNEM})\b", re.I)
LISTING_MIN_RUN = 2

# The files swept: `git ls-files` filtered to these suffixes (690 files, zero
# difference either way), so the sweep cannot drift from what is tracked without
# the floor below noticing.
SWEEP_EXTS = (".md", ".asm", ".inc", ".py", ".tcl", ".txt", ".bas", ".yml")
SWEEP_SKIP = {"build", "evidence", "scratch", ".git", ".claude", "__pycache__", ".vscode"}
MIN_SWEEP_FILES = 600
LISTING_ALLOW = ROOT / "tools" / "citations-listing-allow.txt"


def sweep_files() -> list[str]:
    out = []
    for p in ROOT.rglob("*"):
        if p.suffix not in SWEEP_EXTS or not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if SWEEP_SKIP & set(rel.parts):
            continue
        out.append(str(rel))
    return sorted(out)


def listing_runs(lines):
    """Maximal runs of >= LISTING_MIN_RUN consecutive listing-shaped lines.

    Returns (first_lineno, run_lines). Shared with the self-test so it exercises
    the same code path as the sweep."""
    runs, cur, first = [], [], 0
    for i, line in enumerate(lines):
        if LISTING_LINE.match(line):
            if not cur:
                first = i + 1
            cur.append(line)
        else:
            if len(cur) >= LISTING_MIN_RUN:
                runs.append((first, cur))
            cur = []
    if len(cur) >= LISTING_MIN_RUN:
        runs.append((first, cur))
    return runs


def run_digest(run_lines) -> str:
    return hashlib.sha256("\n".join(run_lines).encode()).hexdigest()[:12]


# The control. Check 1 pins its false positives verbatim; this check cannot, since
# its true-positive vectors are the forbidden artifact and quoting a real one here
# would reproduce a proprietary listing in a second file. So the positive vectors
# are invented synthetic address/mnemonic runs with no provenance, and the
# negative vectors are real forms from our own prose that must never fire. Each
# vector is one source line, so this table is not itself a listing run.
LISTING_SELFTEST = [
    (["1234  ld a,($5678)", "1237  or a", "1238  jr z,$1240"], True),
    (["$A100  push af", "$A101  inc hl"], True),                    # the >=2 boundary
    (["> C000: call $C123", "> C003: ret nz"], True),               # markdown-quoted
    (["  9000.  xor a", "  9001.  ld (hl),a", "  9002.  inc hl"], True),
    (["`B200  di`", "`B201  halt`"], True),                         # backticked
    (["; 7000  ld a,($7A10)", "; 7003  or a"], True),               # an asm comment
    (["4010  jp $4020"], False),                                    # one branch target
    (["the handler must set a flag and or it in", "before it can ret"], False),
    (["ary_alloc:  ld a,(hl)", "            inc hl"], False),       # our own asm source
    (["the window is $11A3..$11AD, 10 bytes", "and both ends are published"], False),
    (["1234  ld a,($5678)", "some prose in between", "1238  jr z,$1240"], False),
]


def listing_selftest_failures():
    bad = []
    for lines, want in LISTING_SELFTEST:
        got = bool(listing_runs(lines))
        if got != want:
            bad.append((lines, want, got))
    return bad


# --- check 6: hex-dump rows ------------------------------------------------------
# This check is narrower than the class it comes from, on purpose.
# docs/spec-audit-citations-bytes.md measures why "raw opcode-byte renderings"
# cannot be a rule:
#
#   * the class is uncovered: 20 offender lines from the two remediation commits
#     carry a hex-byte run and checks 1 and 5 flag 0 of them, one in
#     disk/kernel.asm, which check 1 has always scanned (§2.1);
#   * it is undecidable, by proof rather than threshold: the remediation in
#     tier2-a3-spec.md (§8.77, root cause) kept a row's leading three bytes byte-for-byte and removed only the mnemonics that
#     decoded the routine's body, so offender and hand-reviewed innocent are
#     lexically identical in the hex run (§2.2);
#   * 15 live lines attribute a hex run to the reference machine and all 15 were
#     read and kept; 2 of them are in this tool's own governance documents (§2.3);
#   * allowed-sources.md forbids proprietary bytes "read as anything other than an
#     oracle", which is provenance, not text; clean-room-audit.md (its 2026-07-04
#     disk paper-trail entry) adjudicates a
#     5-byte hex run as legal because it was observed output (§2.4);
#   * the lexical class cannot tell hex from decimal: "10, 20, 30, 40" is a run
#     of hex byte pairs (§2.5).
#
# What survives is the dump row. "Not all groups identical" is not fitting: it
# drops a uniform fill ("00000000 00000000 ...", our own empty region annotated as
# such), which carries no information about anyone's code.
#
# Unlike LISTING_LINE this is not anchored at line start, because a dump lives
# inside a markdown table cell. That is why the rule cannot go genre-blind, and
# why its own self-test vector is a hit on this file; see DUMP_ALLOW below, where
# that is used as the canary.
DUMP_GROUPS = re.compile(
    r"(?<![0-9A-Za-z])[0-9A-Fa-f]{8}(?:\s+[0-9A-Fa-f]{8})+(?![0-9A-Za-z])")


def dump_hits(lines):
    """(lineno, matched_text) for each hex-dump row. Shared with the self-test so
    it exercises the same code path as the sweep."""
    out = []
    for i, line in enumerate(lines):
        for m in DUMP_GROUPS.finditer(line):
            if len({g.upper() for g in m.group(0).split()}) > 1:
                out.append((i + 1, m.group(0)))
                break
    return out


# The single synthetic vector: invented bytes with no provenance or derivation.
# A real positive here would be the artifact itself and the check would find its
# own source. It is the only line in this repo that carries a dump run, which
# makes it a usable canary.
_DUMP_VEC = "a1b2c3d4 e5f60718 293a4b5c"

# Positives cover every genre the check claims, built by prefixing the one vector
# so the genre coverage is auditable and only one source line is a hit.
# Negatives are real forms from our own prose: digests, uniform fills, decimal
# case-index lists, a lone group.
DUMP_SELFTEST = [
    (_DUMP_VEC, True),                                   # bare prose
    (f"; {_DUMP_VEC}", True),                            # asm comment
    (f"# {_DUMP_VEC}", True),                            # python comment
    (f"| `$50A9` | `{_DUMP_VEC}` | note |", True),       # markdown table cell
    (f"    {_DUMP_VEC}  ; trailing comment", True),      # indented + suffixed
    ("2c630d3dfeec727b5ec87c3c3140cfa5fdedc6b6a144d346467e6142b6e33c27  build/disk.rom",
     False),                                             # a sha256 + a path
    ("probes/lib/latch_check.py  5565467e6422  C-BIOS, same window", False),
    ("| Tier-1 | `00000000 00000000 00000000 00000000` (empty) | 6 |", False),
    ("the pad reads FFFFFFFF FFFFFFFF to the end of the region", False),
    ("inserting 10, 20, 30, 40 in that order and re-listing", False),
    ("#    12 15 18 19 50 51 53 54 56 57 60 62 63 64", False),
    ("SIG2 = \"7ef5237dfe18200321f0fb22faf3f1d1e1c9\"", False),  # one long group
]


def dump_selftest_failures():
    bad = []
    for text, want in DUMP_SELFTEST:
        got = bool(dump_hits([text]))
        if got != want:
            bad.append((text, want, got))
    return bad


DUMP_ALLOW = ROOT / "tools" / "citations-dump-allow.txt"


def parse_listing_allow(path=None):
    """(digest -> (relpath, reason)), or an error string.

    This is a control, not a suppression list: every entry must still be produced
    by the sweep. An entry that stops matching is either stale (delete the line)
    or proof the sweep has gone blind, and both exit 2. Entries are anchored on
    the digest of the run's text, never a line number (line numbers rot), and a
    path-level entry would blind the whole file to a second, real listing."""
    path = path or LISTING_ALLOW
    out = {}
    if not path.exists():
        return out
    for n, raw in enumerate(path.read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 2)
        if len(parts) < 3:
            return f"{path.name}:{n}: need '<path> <digest> <reason>'"
        rel, digest, reason = parts
        out[digest] = (rel, reason)
    return out


# --- check 3: section-citation presence (advisory, disk-only) -------------------
SECTION_HDR = re.compile(r"^;\s*-{2,}\s*(.+?)\s*-{2,}\s*$")
# This rule exempts on a token and has no negation window, deliberately. Check 1
# has one; borrowing it here was measured over all 981 commits in
# docs/spec-audit-citations-negation.md:
#
#   * a 3-line negation window adds 38 findings the shipped rule does not make,
#     and 0 of the 38 lack a document citation: precision 0;
#   * it fails structurally: "clean-room" is a negation token and also the prefix
#     of this project's citation convention ("CLEAN-ROOM: published CONST
#     contract (map.grauw.nl) + CHSNS; no oracle bytes"), so the window discards
#     the citation on every header in the house style; and \bno\b matches inside
#     NO-OP, which throws away a §5.3 for a hyphen;
#   * check 1's window is sound where it lives (109 hits, 109 suppressed, all 26
#     lookback-only suppressions read individually and genuine). It does not
#     transfer because check 1's vocabulary is rare and confined to attestations,
#     while this one's is common and sits next to the negation.
#
# The real issue is vocabulary. Sweeping this regex one alternative at a time
# shows 22 of the 25 alternatives exempt nothing; only §, "oracle" and "VDP" were
# load-bearing. VDP is a subsystem abbreviation and ordinary English, and it was
# alone exempting one uncited header, so it is gone: removing it adds 9 findings
# over the same 981 commits and 9 of 9 are genuine (that one header, tracked
# across its moves and rename).
#
# Z80/TMS9918/WD2793 stay: they are part numbers whose datasheets are
# chain-terminating sources per docs/clean-room-audit.md, not prose. PSG stays
# because it has never exempted anything, so removing it would change nothing
# observable. Adding map.grauw.nl was measured as exactly that: 0 changed
# verdicts in 981 commits (negation spec §2.7).
CITATION = re.compile(
    r"§|PROVENANCE|provider-oracle|spec-|-spec\.md|tier2-|datasheet|data book|"
    r"ECMA|FAT spec|WD179|WD2793|MB887|Technical Handbook|MSX2 TH|Z80|TMS9918|"
    r"oracle|own[- ]?design|own[- ]?choice|own code|hardware fact|PSG|"
    r"Microsoft FAT|disk/docs/",
    re.I,
)
# Structural / layout headers that name no derived behaviour, never expected to
# carry a provenance citation.
STRUCTURAL_HDR = re.compile(r"skeleton|pad to|ROM header|cartridge|entry.?point",
                            re.I)
ADVISORY_ALLOW = ROOT / "tools" / "citations-advisory-allow.txt"


def is_comment(line: str) -> bool:
    return line.lstrip().startswith(";")


def section_findings(lines):
    """(lineno, name, verdict) for every `; --- name ---` header in one file.

    verdict is one of:
      "rule"       a bare divider: names nothing, so nothing to cite
      "structural" STRUCTURAL_HDR: layout, never expected to carry provenance
      "on-header"  the citation is on the header line itself
      "cited"      the citation is in the header's own comment block
      "REVIEW"     no citation anywhere in that block: a review candidate

    There is deliberately no line cap: a fixed window misses citations deep in a
    header's block (real ones sit at offset 7, 10, 10 and 11). The block is
    bounded by the code that follows it, not by a constant. See
    docs/spec-audit-citations-review.md §2.2.

    The scan stops at the next section header too, so a header never borrows the
    citation of the section below it. Blank lines do not stop it: a `;` header
    block is routinely broken by bare `;` and by empty lines.

    Shared with the self-test, the sweep and any historical walker so they all
    exercise the same code path."""
    out = []
    for i, line in enumerate(lines):
        m = SECTION_HDR.match(line)
        if not m:
            continue
        name = m.group(1)
        if not name or set(name) <= {"-", "=", " "}:
            out.append((i + 1, name, "rule"))
            continue
        if STRUCTURAL_HDR.search(name):
            out.append((i + 1, name, "structural"))
            continue
        if CITATION.search(line):
            out.append((i + 1, name, "on-header"))
            continue
        verdict = "REVIEW"
        for j in range(i + 1, len(lines)):
            if SECTION_HDR.match(lines[j]):
                break                       # next section — no borrowing
            if not is_comment(lines[j]) and lines[j].strip():
                break                       # code before a cite
            if CITATION.search(lines[j]):
                verdict = "cited"
                break
        out.append((i + 1, name, verdict))
    return out


def advisory_digest(rel: str, name: str) -> str:
    """Anchor for the acknowledged list: the header's name, never its line number.

    Line numbers rot on every edit above them, and a path-level entry would blind
    a whole file to a second, real uncited header."""
    return run_digest([f"{rel}|{name}"])


# The control check 3 needs like checks 1, 5 and 6: its green state is "here are N
# things, all fine", identical whether the rule works or not
# (docs/spec-audit-citations-review.md §2.4).
#
# Unlike check 5's, these positive vectors are safe to write down: check 3 refuses
# a property (no citation present), not a kind of text, so a positive vector is
# just a header with nothing to cite. They are synthetic: pinning real tree text
# would rot on every comment edit, and one vector per shape is cheaper than one
# per instance.
def _hdr(name):
    return f"; --- {name} " + "-" * max(2, 60 - len(name))


_FILL = ["; this line carries no citation of any kind",
         "; nor does this one, it is only continuation prose",
         "; still nothing citable here",
         "; more of the same",
         "; and more",
         "; and yet more",
         "; padding continues",
         "; padding continues further",
         "; nearly there now",
         "; last of the filler"]

SECTION_SELFTEST = [
    # (label, lines, expected verdicts in order)
    ("cite at offset 1",
     [_hdr("fdc reset"), "; grounded on the WD2793 datasheet, table 4", "  xor a"],
     ("cited",)),
    ("cite at offset 6 — the old cap's boundary",
     [_hdr("media byte")] + _FILL[:5] + ["; see PROVENANCE.md for the derivation"],
     ("cited",)),
    ("cite at offset 7 — the class the 6-line cap could not see",
     [_hdr("media byte")] + _FILL[:6] + ["; see PROVENANCE.md for the derivation"],
     ("cited",)),
    ("cite at offset 11 — the deepest real case in the tree",
     [_hdr("media byte")] + _FILL[:10] + ["; see PROVENANCE.md for the derivation"],
     ("cited",)),
    ("blank and bare-; lines do not break the block",
     [_hdr("sector map"), ";", "", "; prose", ";",
      "; derived from the FAT spec, section 3"],
     ("cited",)),
    ("cite on the header line itself",
     [_hdr("boot record (Microsoft FAT spec §3.1)"), "; prose", "  ld a,1"],
     ("on-header",)),
    ("structural header needs no citation",
     [_hdr("ROM skeleton"), "  org $4000"],
     ("structural",)),
    ("no cite, then code",
     [_hdr("write path"), "; prose", "; more prose", "; still more", "  ld a,b"],
     ("REVIEW",)),
    ("code on the very next line",
     [_hdr("stub table"), "  ret"],
     ("REVIEW",)),
    ("must not borrow the NEXT section's citation",
     [_hdr("write path"), "; prose",
      _hdr("read path (PROVENANCE.md §FDC)"), "; prose", "  ld a,b"],
     ("REVIEW", "on-header")),
    ("a bare divider names nothing",
     ["; " + "-" * 70, "  nop"],
     ("rule",)),
    ("an ordinary comment is not a section header",
     ["; write path — an ordinary comment, not a header", "  ld a,b"],
     ()),
    # The pair that pins the vocabulary edge: a subsystem abbreviation used as an
    # ordinary noun is not a citation, but a real hardware document still is.
    # Re-adding VDP to CITATION fails the first; over-applying the removal to
    # `datasheet` fails the second.
    ("a bare subsystem abbreviation in prose is not a citation",
     [_hdr("interrupt shim"),
      "; a bare VDP ack is not enough here: the caller needs the timer hooks",
      "; too, which only the main BIOS runs.", "  ei"],
     ("REVIEW",)),
    ("a real hardware document still exempts",
     [_hdr("interrupt shim"),
      "; timing grounded on the TMS9918 datasheet, section 2.1", "  ei"],
     ("cited",)),
]


def section_selftest_failures():
    bad = []
    for label, lines, want in SECTION_SELFTEST:
        got = tuple(v for _, _, v in section_findings(lines))
        if got != want:
            bad.append((label, want, got))
    return bad


def audit_file(rel: str, check_sections: bool):
    """Return (gating, advisory) finding lists for one file.

    Each finding is (severity, lineno, message).
    """
    path = ROOT / rel
    gating, advisory = [], []
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError as e:
        return [("ERROR", 0, f"cannot read: {e}")], []

    # check 1: forbidden-source scan (gating)
    for i, line in enumerate(lines):
        if forbidden_hit(lines, i):
            gating.append(
                ("FORBIDDEN", i + 1,
                 f"forbidden-source token used affirmatively: {line.strip()!r}")
            )

    # check 2: per-file attestation in the header block (gating)
    if not ATTESTATION.search(header_block(lines)):
        gating.append(
            ("NO-ATTEST", 1,
             "no clean-room / no-disassembly / PROVENANCE attestation in header")
        )

    # check 3: section-citation presence (advisory, disk-style headers only)
    if check_sections:
        for ln, name, verdict in section_findings(lines):
            if verdict == "REVIEW":
                advisory.append(
                    ("REVIEW", ln, f"section header without inline citation: {name!r}",
                     advisory_digest(rel, name))
                )

    return gating, advisory


def audit_private(rel: str):
    """check 4: a private-only citation in a provenance-bearing file (gating)."""
    findings = []
    try:
        lines = (ROOT / rel).read_text(errors="replace").splitlines()
    except OSError as e:
        return [("ERROR", 0, f"cannot read: {e}")]
    for i, line in enumerate(lines):
        if PRIVATE_REF.search(line):
            findings.append(
                ("PRIVATE-REF", i + 1,
                 f"provenance cites a private artifact (must resolve public): "
                 f"{line.strip()!r}")
            )
    return findings


# --- the control on the controls ------------------------------------------------
# An emptied self-test table prints "0/0" and exits 0, which reads like "12/12".
# That is the same defect MIN_FILES closes one level out: a collapsed denominator
# reads as success. The acknowledged list does not cover it: emptying a table
# blinds the control, not the rule, so the findings are unchanged and the run is
# green; what goes unnoticed is the next rule change.
#
# Not caught, by design: trimming 14 vectors to 9 still passes. What is closed is
# a blinded control reading as green, not vector attrition. Attrition's defence
# is that each vector is here because a knife or a measurement put it there; see
# docs/spec-audit-citations-negation.md §3.4.
MIN_SELFTEST_ROWS = 8


def selftest_table_failures():
    """Tables too small, or missing a whole sense. Both mean the control controls
    nothing: an instrument verdict (exit 2), not a tree one."""
    bad = []
    tables = [
        ("check 1 rule", RULE_SELFTEST,
         [w for _, w in RULE_SELFTEST], [True, False]),
        ("check 5 listing", LISTING_SELFTEST,
         [w for _, w in LISTING_SELFTEST], [True, False]),
        ("check 6 dump", DUMP_SELFTEST,
         [w for _, w in DUMP_SELFTEST], [True, False]),
        # check 3 classifies into verdicts, not booleans: it must keep at least
        # one vector that must be flagged and one that must be exempted.
        ("check 3 section", SECTION_SELFTEST,
         [v for _, _, want in SECTION_SELFTEST for v in want],
         ["REVIEW", "cited"]),
    ]
    for label, table, senses, needed in tables:
        if len(table) < MIN_SELFTEST_ROWS:
            bad.append(f"{label}: {len(table)} vector(s), floor "
                       f"{MIN_SELFTEST_ROWS} — a gutted table classifies "
                       f"nothing and still prints N/N.")
        missing = [s for s in needed if s not in senses]
        if missing:
            bad.append(f"{label}: no vector expecting {missing} — a table of one "
                       f"sense passes however the rule is broken in the other.")
    return bad


def main(argv):
    targets = argv[1:] or ["disk", "basic", "tape"]
    unknown = [t for t in targets if t not in TARGETS]
    if unknown:
        print(f"unknown target(s): {', '.join(unknown)}", file=sys.stderr)
        print(f"known: {', '.join(TARGETS)}", file=sys.stderr)
        return 2

    bad = selftest_table_failures()
    if bad:
        print("INSTRUMENT NOT WORKING — a self-test table has been gutted:",
              file=sys.stderr)
        for msg in bad:
            print(f"  {msg}", file=sys.stderr)
        print("Nothing below this was measured. Restore the vectors.",
              file=sys.stderr)
        return 2

    bad = selftest_failures()
    if bad:
        print("INSTRUMENT NOT WORKING — check 1's rule self-test misclassified:",
              file=sys.stderr)
        for text, want, got in bad:
            print(f"  expected {'FLAG' if want else 'pass'}, got "
                  f"{'FLAG' if got else 'pass'}: {text!r}", file=sys.stderr)
        print("Nothing below this was measured. Fix FORBIDDEN/NEGATION.",
              file=sys.stderr)
        return 2

    bad = listing_selftest_failures()
    if bad:
        print("INSTRUMENT NOT WORKING — check 5's listing self-test misclassified:",
              file=sys.stderr)
        for lines, want, got in bad:
            print(f"  expected {'FLAG' if want else 'pass'}, got "
                  f"{'FLAG' if got else 'pass'}: {lines!r}", file=sys.stderr)
        print("Nothing below this was measured. Fix LISTING_LINE.", file=sys.stderr)
        return 2

    bad = dump_selftest_failures()
    if bad:
        print("INSTRUMENT NOT WORKING — check 6's hex-dump self-test misclassified:",
              file=sys.stderr)
        for text, want, got in bad:
            print(f"  expected {'FLAG' if want else 'pass'}, got "
                  f"{'FLAG' if got else 'pass'}: {text!r}", file=sys.stderr)
        print("Nothing below this was measured. Fix DUMP_GROUPS.", file=sys.stderr)
        return 2

    bad = section_selftest_failures()
    if bad:
        print("INSTRUMENT NOT WORKING — check 3's section self-test misclassified:",
              file=sys.stderr)
        for label, want, got in bad:
            print(f"  {label}: expected {want}, got {got}", file=sys.stderr)
        print("Nothing below this was measured. Fix section_findings().",
              file=sys.stderr)
        return 2

    short = [(t, len(TARGETS[t]), MIN_FILES[t]) for t in targets
             if len(TARGETS[t]) < MIN_FILES.get(t, 0)]
    if short:
        print("INSTRUMENT NOT WORKING — a scan list collapsed below its floor:",
              file=sys.stderr)
        for t, n, floor in short:
            print(f"  {t}: {n} file(s), floor {floor} — a glob stopped matching, "
                  "so a smaller sweep would have read as a cleaner tree.",
                  file=sys.stderr)
        return 2

    adv_allow = parse_listing_allow(ADVISORY_ALLOW)
    if isinstance(adv_allow, str):
        print(f"INSTRUMENT NOT WORKING — {adv_allow}", file=sys.stderr)
        return 2

    print("clean-room citation audit (mechanical half — not a full paper trail)")
    print(f"rule self-test {len(RULE_SELFTEST)}/{len(RULE_SELFTEST)}, "
          f"listing self-test {len(LISTING_SELFTEST)}/{len(LISTING_SELFTEST)}, "
          f"dump self-test {len(DUMP_SELFTEST)}/{len(DUMP_SELFTEST)}, "
          f"section self-test {len(SECTION_SELFTEST)}/{len(SECTION_SELFTEST)}\n")
    gating_total = advisory_total = 0
    adv_unacked, adv_seen = [], set()
    for target in targets:
        print(f"== {target} == ({len(TARGETS[target])} files scanned, "
              f"{len(provenance_files(target))} provenance-bearing)")
        t_gate = t_adv = 0
        for rel in TARGETS[target]:
            gating, advisory = audit_file(rel, target in INLINE_CITE_TARGETS)
            for sev, ln, msg in gating:
                print(f"  [{sev}] {rel}:{ln}: {msg}")
                t_gate += 1
            for sev, ln, msg, digest in advisory:
                adv_seen.add(digest)
                if digest in adv_allow:
                    print(f"  [acknowledged] {rel}:{ln}: {msg} ({digest}) — "
                          f"{adv_allow[digest][1]}")
                else:
                    print(f"  [{sev}] {rel}:{ln}: {msg} ({digest}) — NOT "
                          f"acknowledged. Triage it, then record the judgement in "
                          f"{ADVISORY_ALLOW.name}.")
                    adv_unacked.append((rel, ln, digest))
                t_adv += 1
        # check 4: private-reference scan across all provenance-bearing files
        for rel in provenance_files(target):
            for sev, ln, msg in audit_private(rel):
                print(f"  [{sev}] {rel}:{ln}: {msg}")
                t_gate += 1
        if t_gate == 0:
            print("  clean — attestations present, no unattested forbidden source"
                  + ("" if t_adv == 0 else f"  ({t_adv} advisory review candidate(s))"))
        gating_total += t_gate
        advisory_total += t_adv
        print()

    # check 5: decoded-instruction listings. Repo-wide, never per-target, because
    # the class lives in shipped asm comments and in prose.
    allow = parse_listing_allow()
    if isinstance(allow, str):
        print(f"INSTRUMENT NOT WORKING — {allow}", file=sys.stderr)
        return 2
    swept = sweep_files()
    if len(swept) < MIN_SWEEP_FILES:
        print("INSTRUMENT NOT WORKING — the listing sweep collapsed below its "
              f"floor: {len(swept)} file(s), floor {MIN_SWEEP_FILES}. A glob "
              "stopped matching, so a smaller sweep would have read as a cleaner "
              "tree.", file=sys.stderr)
        return 2

    print(f"== listing shape == ({len(swept)} files swept, "
          f"{len(allow)} allowlisted)")
    listing_gate = 0
    seen_digests = set()
    for rel in swept:
        try:
            lines = (ROOT / rel).read_text(errors="replace").splitlines()
        except OSError as e:
            print(f"  [ERROR] {rel}: cannot read: {e}")
            listing_gate += 1
            continue
        for start, run in listing_runs(lines):
            digest = run_digest(run)
            seen_digests.add(digest)
            if digest in allow:
                print(f"  [allowed] {rel}:{start}: {len(run)}-line listing "
                      f"({digest}) — {allow[digest][1]}")
                continue
            print(f"  [LISTING] {rel}:{start}: {len(run)} consecutive "
                  f"<address> <mnemonic> lines — a rendered instruction listing. "
                  f"If this is our own or an admissible source, allowlist it with "
                  f"a reason in {LISTING_ALLOW.name} (digest {digest}); if it "
                  f"decodes a proprietary binary, reground it on the black-box "
                  f"observation it rests on.")
            listing_gate += 1
    # The allowlist as canary: an entry that stops matching is a stale entry or a
    # blind sweep, and both are the instrument, not the tree.
    stale = [d for d in allow if d not in seen_digests]
    if stale:
        print("INSTRUMENT NOT WORKING — allowlisted listing(s) no longer detected:",
              file=sys.stderr)
        for d in stale:
            print(f"  {allow[d][0]} ({d}) — either the text was regrounded "
                  f"(delete the line) or the sweep has gone blind.", file=sys.stderr)
        return 2
    if listing_gate == 0:
        print("  clean — no unallowlisted decoded-instruction listings")
    gating_total += listing_gate
    print()

    # check 6: hex-dump rows — same sweep (so MIN_SWEEP_FILES already guards it).
    dump_allow = parse_listing_allow(DUMP_ALLOW)
    if isinstance(dump_allow, str):
        print(f"INSTRUMENT NOT WORKING — {dump_allow}", file=sys.stderr)
        return 2
    print(f"== hex-dump rows == ({len(swept)} files swept, "
          f"{len(dump_allow)} allowlisted)")
    dump_gate = 0
    seen_dump = set()
    for rel in swept:
        try:
            lines = (ROOT / rel).read_text(errors="replace").splitlines()
        except OSError as e:
            print(f"  [ERROR] {rel}: cannot read: {e}")
            dump_gate += 1
            continue
        for lineno, text in dump_hits(lines):
            digest = run_digest([text])
            seen_dump.add(digest)
            if digest in dump_allow:
                print(f"  [allowed] {rel}:{lineno}: hex-dump row ({digest}) — "
                      f"{dump_allow[digest][1]}")
                continue
            print(f"  [DUMP] {rel}:{lineno}: a run of 8-hex-character groups — a "
                  f"hex dump of a binary. If it dumps a proprietary binary "
                  f"(reference ROM / MSXDOS.SYS / COMMAND.COM) it is ✗ and must be "
                  f"regrounded on the black-box observation it rests on; if it is "
                  f"ours or an admissible source, allowlist it with a reason in "
                  f"{DUMP_ALLOW.name} (digest {digest}).")
            dump_gate += 1
    stale = [d for d in dump_allow if d not in seen_dump]
    if stale:
        print("INSTRUMENT NOT WORKING — allowlisted hex-dump row(s) no longer "
              "detected:", file=sys.stderr)
        for d in stale:
            print(f"  {dump_allow[d][0]} ({d}) — either the text changed (delete "
                  f"the line) or the sweep has gone blind.", file=sys.stderr)
        return 2
    if dump_gate == 0:
        print("  clean — no unallowlisted hex-dump rows  (narrow by design: this "
              "is the dump ROW only, not the raw-byte class — "
              "docs/spec-audit-citations-bytes.md §3.1)")
    gating_total += dump_gate
    print()

    # The acknowledged advisory set. The finding stays advisory: whether an uncited
    # header is a defect is a call docs/clean-room-audit.md reserves for a human.
    # What is pinned is the set, which must still be exactly what was triaged. Both
    # directions exit 2, not 1: a moved set means nothing below was measured
    # against a current triage, not that the tree regressed.
    #
    # Checking both directions keeps a missing allowlist file loud: with no
    # entries, "nothing to be stale about" would degrade to rc 1, whereas the
    # entries then read as unacknowledged, which is 2.
    # then read as unacknowledged instead, which is still 2.
    if INLINE_CITE_TARGETS <= set(targets):
        stale = [d for d in adv_allow if d not in adv_seen]
        if stale:
            print("INSTRUMENT NOT WORKING — acknowledged advisory header(s) no "
                  "longer reported:", file=sys.stderr)
            for d in stale:
                print(f"  {adv_allow[d][0]} ({d}) — either the header gained a "
                      f"citation (delete the line) or check 3 has gone blind.",
                      file=sys.stderr)
            return 2
    if adv_unacked:
        print("INSTRUMENT NOT WORKING — the advisory set no longer matches what "
              "was triaged:", file=sys.stderr)
        for rel, ln, d in adv_unacked:
            print(f"  {rel}:{ln} ({d}) — a section header with no inline citation "
                  f"that nobody has judged. Triage it against "
                  f"docs/clean-room-audit.md's chain, then record the judgement "
                  f"in {ADVISORY_ALLOW.name}.", file=sys.stderr)
        return 2

    if advisory_total:
        print(f"ADVISORY: {advisory_total} section header(s) without an inline "
              "citation, all acknowledged — review candidates for the human paper "
              "trail, not gate failures. The SET is pinned "
              f"({ADVISORY_ALLOW.name}); the judgement is not.\n")

    if gating_total:
        print(f"GATING FINDINGS: {gating_total}. Mechanical floor breached — fix "
              "before the next paper trail. A clean result here still needs the "
              "human black-box probe judgement (docs/clean-room-audit.md).")
        return 1
    print("CLEAN (gating checks). The non-mechanical hop — 'is each cited probe "
          "genuinely black-box?' — still requires a human paper-trail pass.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
