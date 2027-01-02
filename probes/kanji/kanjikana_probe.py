"""What INPUT$(1) gets for kana and graphic keys in the kanji mode. python3 probes/kanji/kanjikana_probe.py --record | --check MACHINE...
The answers are from the FS-A1WX, FS-A1WSX, FS-A1ST and FS-A1GT, all four the same. Our MSX2+ has its kana on other keys (in the order of the
syllabary, which the machine's file chooses): there each code outside the kanji mode has to become the one it becomes on the originals.
CLEAN-ROOM: keys go in, and our own BASIC program prints the codes it received."""
import os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "lib"), HERE]
import probe_tmp  # noqa: F401
import omsx_preflight, omsx_repl
import kanjikeys_probe as K
from concurrent.futures import ThreadPoolExecutor

ORIGINALS = ["Panasonic_FS-A1WX", "Panasonic_FS-A1WSX", "Panasonic_FS-A1ST", "Panasonic_FS-A1GT"]
OUT = os.path.join(HERE, "..", "..", "evidence", "kanjikana_probe.out")
PLAIN = [k for k in K.KEYS if len(k) == 1 or k in ("yen", "SPACE")]
K.KEYS["KANA_KEY"] = (6, 16)
KANJI, ANK = ["CALLKANJI0"], ["CALLKANJI0", "CALLANK"]
FKEYS = KANJI + ['KEY1,"a"+CHR$(145)+CHR$(177)+"b"', 'KEY2,"a"+CHR$(1)+"G"+CHR$(128)+"b"']
# group: what is typed first, the locks switched on, the keys
GROUPS = {
    "kana": (KANJI, ["KANA"], [("", k) for k in PLAIN]), "kana, SHIFT": (KANJI, ["KANA"], [("SHIFT", k) for k in PLAIN]),
    "katakana": (KANJI, ["KANA", "CAPS"], [("", k) for k in PLAIN]), "katakana, SHIFT": (KANJI, ["KANA", "CAPS"], [("SHIFT", k) for k in PLAIN]),
    "GRAPH": (KANJI, [], [("GRAPH", k) for k in PLAIN]), "after CALL ANK, kana": (ANK, ["KANA"], [("", k) for k in PLAIN]),
    "after CALL ANK, kana, SHIFT": (ANK, ["KANA"], [("SHIFT", k) for k in PLAIN]),
    "SCREEN 5, kana": (KANJI + ["5SCREEN5"], ["KANA"], [("", k) for k in PLAIN[:12]]),
    "Latin letters": (KANJI, [], [("SHIFT", "KANA_KEY")] + [("", k) for k in "kannttakyo-"]),
    "function keys": (FKEYS, [], [("", "F1"), ("", "F2"), ("KANA", "F1")]),
}


def ask(job):
    machine, group = job
    before, locks, keys = GROUPS[group]
    td = tempfile.mkdtemp(prefix="kc_")
    out, printer, script = (os.path.join(td, x) for x in "ops")
    s = omsx_repl.key_proc() + f"\nset save_settings_on_exit false\nset throttle off\nset printerlogfilename {{{printer}}}\nplug printerport logger\n"
    s += 'after time 14 {__key "\\r"}\nafter time 17 {__key "SCREEN0:WIDTH40\\r"}\n'
    t = 19
    for line in before + ['10 A$=INPUT$(1):LPRINTHEX$(ASC(A$));" ";:GOTO10', "RUN"]:
        for i in range(0, len(line) + 1, 30):
            s += f"after time {t:.1f} {{{K.typed((line + chr(13))[i:i + 30])}}}\n"
            t += 1.2
    for x in locks:
        r, b = K.LOCK[x]
        s += f"after time {t:.1f} {{keymatrixdown {r} {b}}}\nafter time {t + .1:.1f} {{keymatrixup {r} {b}}}\n"
        t += .5
    for how, key in keys:                       # a ! behind each key: its end
        s += f"after time {t:.2f} {{{K.press(how, key)}}}\nafter time {t + 1:.2f} {{__key \"!\"}}\n"
        t += 1.4
    s += f'after time {t + 1} {{unplug printerport; set kc_f [open {{{out}}} w]; puts $kc_f "@@END"; close $kc_f; exit}}\n'
    open(script, "w").write(s)
    omsx_repl.run_to_end([omsx_preflight.find_omsx(), "-machine", machine, "-command", "set renderer none", "-script", script], out, 100)
    got = open(printer, "rb").read()
    for x in (b"\x1bK", b"\x1bH", b"\0", b"\r\n"):  # the originals print in the code of a kanji printer
        got = got.replace(x, b"")
    got = got.decode("latin-1").split("21 ")
    assert len(got) == len(keys) + 1, f"{machine} {group}: {len(got) - 1} of {len(keys)} keys answered"
    return machine, group, [("+".join(filter(None, k)), "".join(c.split()) or "nothing") for k, c in zip(keys, got)]


def recorded():
    answers = {}
    for line in open(OUT, encoding="utf-8"):
        if line.startswith("== "):
            answers[line[3:].rstrip("\n")] = now = []
        elif line.startswith("  "):
            now += [tuple(x.rsplit("=", 1)) for x in line.split()]
    return answers


if __name__ == "__main__":
    record = "--record" in sys.argv
    machines = ORIGINALS if record else [x for x in sys.argv[1:] if x != "--check"]
    with ThreadPoolExecutor(8) as ex:
        got = {(m, g): a for m, g, a in ex.map(ask, [(m, g) for m in machines for g in GROUPS])}
    if record:
        for g in GROUPS:
            assert all(got[m, g] == got[ORIGINALS[0], g] for m in ORIGINALS), g + ": the originals differ"
        with open(OUT, "w", encoding="utf-8") as f:
            f.write("# command: python3 probes/kanji/kanjikana_probe.py --record\n# key=the codes INPUT$(1) got, the same on " + ", ".join(ORIGINALS) + "\n")
            for g in GROUPS:
                a = [f"{k}={c}" for k, c in got[ORIGINALS[0], g]]
                f.write(f"== {g}\n" + "".join("  " + " ".join(a[i:i + 12]) + "\n" for i in range(0, len(a), 12)))
        sys.exit(0)
    want, bad = recorded(), 0
    full = {c: d for g in ("kana", "kana, SHIFT") for (_, c), (_, d) in zip(want["after CALL ANK, " + g], want[g])}
    for m in machines:
        for g in GROUPS:
            a, b = got[m, g], want[g]
            if "MSX2P" in m and "kana" in g:
                if g not in ("kana", "kana, SHIFT"):
                    continue
                b = [(k, full.get(c, c)) for k, c in got[m, "after CALL ANK, " + g]]
            if a != b:
                bad += 1
                print(f"{m} {g}: DIFFERENT", [x for x in a if x not in b][:8], "recorded", [x for x in b if x not in a][:8])
        print(f"{m}: {len(GROUPS)} groups of keys compared")
    sys.exit(1 if bad else 0)
