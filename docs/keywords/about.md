<!--
Copyright (c) 2026 Joost Yervante Damad
SPDX-License-Identifier: BSD-2-Clause
-->

# About the keyword and concept pages

← [Keyword pages](README.md)

This page is for people who maintain them. The working notes behind them, measurements, designs and plans, are in `docs/archive/`; the pages say what came out of it.

## The rules

- **A page says how it is, not how it came to be.** No dates, item names or old faults. Those are in the git history and in [`todo/done`](../../todo/done).
- **The reader's part comes first:** what the word does, the syntax, the details, an example, and what newer machines add. Then the differences from
  the original machines. How it was measured and where the code is come last, and short.
- **Every statement about zerobas is measured**, on zerobas and on an original machine, both in openMSX. What was not measured is listed as such.
- **Change the page together with the code.**
- **The line under the title** says whether a difference is known, and links to the list.
- **No speed figures**, unless the speed is the point.

How well each keyword is tested is in the generated [tier status](../tier-status.md).

## The examples

[`probes/basic/kwdoc_examples.py`](../../probes/basic/kwdoc_examples.py) types the `## Example` block of every page on zerobas and on an original machine, and compares both screens with
each other and with the page. The first comment line of a page says how:

```
<!-- example: reference=VG-8020 disk=no -->
<!-- example: reference=CF-3300 disk=yes run=LIST answers="5|JOOST" wait=12 -->
<!-- example: verify=no reason="needs a cassette" -->
```

`python3 -u probes/basic/kwdoc_examples.py [--dir DIR] [--write] [KEYWORD …]` runs it. A typed line has at most 39
characters. The screens are kept as `evidence/kwdoc_<keyword>.out`, which the page links to. An example that needs a tape, a printer or keys pressed at the right moment
is not run.
