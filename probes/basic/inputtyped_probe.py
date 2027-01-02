#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""INPUT and LINE INPUT: what a typed answer does, and what INPUT # and LINE INPUT # make of odd numbers and long items in a file.

CLEAN-ROOM: black box. Lines are typed and the screen is read; the file is one the same run recorded on tape. No ROM byte is read.
An answer stands in [ ]; [] is the RETURN key alone. The last column is what stands on the screen behind the last line typed.

usage: inputtyped_probe.py [MACHINE ...]
       inputtyped_probe.py --check [MACHINE]     every answer as the recorded one of the VG-8020 (inputtyped_probe.out)
"""
import concurrent.futures as cf, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), d) for d in ("tape",)]
import tapecells_probe as T  # noqa: E402
MACHINES = ["Philips_VG_8020", "Philips_NMS_8250", "zerobas_MSX1_EU"]
N, S = "A=8:INPUT A:PRINT A;1", 'A$="q":INPUT A$:PRINT A$;1'
NN = "A=8:B=9:INPUT A,B:PRINT A;B;1"
TYPED = [
    [[N, "1E99"], [N, "&"], [N, "&HG"], [N, "&H1G", "7"], [N, ""], [N, ","], [S, ""], [S, "  "], [NN, ""], [NN, "3", ""], [NN, ",4"], [NN, "3,"]],
    [["INPUT A%:PRINT A%", "99999"], [NN, "12,3X", "5,6"], ["INPUT A$,B:PRINT A$;B", '"X"Y,2', '"X" ,2'], ["INPUT A,B,C:PRINT A;B;C", "1", "2,3,4"],
     ["INPUT A$:PRINT A$", "A:B C ,D"], ["DIM D(2):INPUT D(1),D(3)", "4"], ["LINE INPUT A$:PRINT LEN(A$)", ""], ["INPUT A,A$:PRINT A;A$", "1", '"Q'],
     ['A$="q":LINE INPUT A$:PRINT A$;1', "  "]]]
OPEN = [(3, "!new"), (4, "CLEAR 2000"), (15, 'OPEN"CAS:T"FOR OUTPUT AS#1')]
READ = [(25, "CLOSE"), (3, "!rewind"), (30, 'OPEN"CAS:T"FOR INPUT AS#1'), (20, "PRINT 1")]
ODD = ["1E99", "&HG", "ABC", "&H1G", "99999", "-", "1-2", "7"]
LONG = [255, 1, 254, 2, 255, 3, 255, 4]
FILE = [(OPEN + [(9, 'PRINT#1,"%s"' % x) for x in ODD] + READ, [(9, "A=5:INPUT#1,A:PRINT A")] * 4 + [(9, "A%=5:INPUT#1,A%:PRINT A%")] + [(9, "A=5:INPUT#1,A:PRINT A")] * 3),
        (OPEN + [(9, 'PRINT#1,STRING$(%d,"x")' % n) for n in LONG] + READ, [(9, "LINEINPUT#1,A$:PRINTLEN(A$)")] * 5 + [(9, "INPUT#1,A$:PRINTLEN(A$)")] * 3 + [(9, "INPUT#1,A:PRINTA")])]
GROUPS = {}
for k, g in enumerate(TYPED):
    T.GROUPS[f"typed{k}"] = [(4, x) for s in g for x in ["CLS"] + s]
    ends, at = [], 0
    for s in g:
        at += len(s) + 1
        ends.append(at - 1)
    GROUPS[f"typed{k}"] = (at, ends, [s[0] + " <- " + " ".join("[%s]" % x for x in s[1:]) for s in g])
for k, (setup, reads) in enumerate(FILE):
    T.GROUPS[f"file{k}"] = setup + reads
    GROUPS[f"file{k}"] = (len(reads), range(len(reads)), [("%s | " % ODD[i] if not k else "%d. " % (i + 1)) + r[1] for i, r in enumerate(reads)])


def answers(machines):
    """[(the line, {machine: its answer})]"""
    rows = []
    with cf.ThreadPoolExecutor(6) as ex:
        out = {(m, g): ex.submit(T.run, (m, g)) for m in machines for g in GROUPS}
        for g, (n, ends, names) in GROUPS.items():
            for i, name in zip(ends, names):
                row = {}
                for m in machines:
                    got = [x for x in out[m, g].result() if "\t" in x][-n:]    # openMSX's own warnings are no answers
                    text = got[i].split("\t")[-1] if i < len(got) else "INCOMPLETE"
                    if g.startswith("file"):
                        text = text.split(T.GROUPS[g][-n + i][1])[-1]
                    for ok in (" / Ok", " / ZB"):
                        text = text.removesuffix(ok)
                    row[m] = text.strip(" /")
                rows.append((name.rstrip(), row))
    return rows


def recorded(machine):
    want, name = {}, ""
    for line in open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "evidence", "inputtyped_probe.out")):
        if line.startswith("    "):
            m, _, text = line.strip().partition(" ")
            if m == machine:
                want[name] = text.strip()
        else:
            name = line.rstrip()
    return want


def check(machine):
    want, bad = recorded("Philips_VG_8020"), 0
    rows = answers([machine])
    for name, row in rows:
        if row[machine] != want.get(name):
            bad += 1
            print(f"FAIL {name}\n     want {want.get(name)}\n     got  {row[machine]}")
    bad += len(rows) != len(want)
    print(f"RESULT: {len(rows)} answers of {len(want)} recorded, {bad} differ")
    return bool(bad)


def main():
    if sys.argv[1:2] == ["--check"]:
        raise SystemExit(check(sys.argv[2] if sys.argv[2:] else "zerobas_MSX1_EU"))
    machines = sys.argv[1:] or MACHINES
    print(" ".join(["# command: python3 probes/basic/inputtyped_probe.py"] + sys.argv[1:]))
    print("# the file of the last block: lines of %s characters" % ", ".join(map(str, LONG)))
    for name, row in answers(machines):
        print(name)
        for m, text in row.items():
            print(f"    {m:18} {text}")


if __name__ == "__main__":
    main()
