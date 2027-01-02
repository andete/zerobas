# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""The statements of disksweep.py: group -> (the kind of disk, statements), each typed at the prompt; and the disks."""

# Left out on purpose:
# - a comma in PRINT#: it pads 3, 9, 12 or 14 spaces, by the maker of the disk ROM; ours 14, as the VG-8020 with the NMS 1200.
# - BSAVE ,S without CLEAR n,address: the originals read the screen's memory until free memory is full, whatever length is asked, so a
#   program's bytes in unprotected memory are lost there; ours reads what is asked.
# where a growing file's one cluster is, and the free ones around it
NEAR = [(50, (49, 51)), (150, (149, 152)), (250, (248, 253)), (350, (346, 347, 353)), (20, (2, 39)), (600, (570, 610, 611))]
GROUPS = {
    "modes": ("empty", [
        "MAXFILES=3", "OPEN\"A.TXT\"FOR OUTPUT AS#1", "PRINT#1,\"HELLO\"", "CLOSE", "OPEN\"A.TXT\"FOR APPEND AS#1", "PRINT#1,\"MORE\";5", "CLOSE",
        "OPEN\"A.TXT\"FOR INPUT AS#1", "INPUT#1,A$", "CLOSE", "OPEN\"E.TXT\"FOR OUTPUT AS#1", "CLOSE", "OPEN\"A.TXT\"FOR OUTPUT AS#1", "CLOSE",
        "OPEN\"B.TXT\"FOR OUTPUT AS#1", "FORI=1TO50:PRINT#1,STRING$(28,65):NEXT", "CLOSE", "OPEN\"C1.TXT\"FOR OUTPUT AS#1", "OPEN\"C2.TXT\"FOR OUTPUT AS#2",
        "FORI=1TO40:PRINT#1,I;I:PRINT#2,I:NEXT", "CLOSE#2", "PRINT#1,\"END\"", "CLOSE#1", "OPEN\"NODOT\"FOR OUTPUT AS#1", "PRINT#1,STRING$(254,66)", "PRINT#1,STRING$(254,67)",
        "CLOSE", "OPEN\"b.txt\"FOR APPEND AS#1", "PRINT#1,\"X\"", "CLOSE", "OPEN\"512.TXT\"FOR OUTPUT AS#1", "PRINT#1,STRING$(255,68);", "PRINT#1,STRING$(255,69);\"FF\";", "CLOSE",
        "OPEN\"512.TXT\"FOR APPEND AS#1", "CLOSE", "OPEN\"512.TXT\"FOR APPEND AS#1", "PRINT#1,\"G\";", "CLOSE"]),
    "random": ("empty", [
        "OPEN\"R.DAT\"AS#1LEN=32", "FIELD#1,8ASA$,24ASB$", "LSETA$=\"ONE\":RSETB$=\"TWO\"", "PUT#1,1", "PUT#1,5", "LSETA$=\"SIX\":PUT#1", "CLOSE", "OPEN\"R.DAT\"AS#1LEN=100",
        "FIELD#1,100ASA$", "LSETA$=STRING$(100,90)", "PUT#1,3", "GET#1,1", "PUT#1,12", "CLOSE", "OPEN\"R.DAT\"AS#1", "FIELD#1,200ASA$", "LSETA$=\"LAST\"", "PUT#1,2", "PUT#1,30", "CLOSE",
        "OPEN\"R.DAT\"AS#1LEN=1", "FIELD#1,1ASA$", "LSETA$=\"!\"", "PUT#1,700", "CLOSE", "OPEN\"N.DAT\"AS#1", "CLOSE", "OPEN\"M.DAT\"AS#1", "PUT#1,40", "CLOSE"]),
    "programs": ("empty", [
        "10 PRINT\"HELLO\"", "20 GOTO 10", "SAVE\"P\"", "SAVE\"P.ASC\",A", "SAVE\"P\"", "30 REM"+"X" * 30, "SAVE\"P\"", "CLEAR200,&HC000", "FORI=0TO600:POKE&HC000+I,IAND255:NEXT",
        "FORI=0TO600:VPOKE8192+I,IMOD251:NEXT", "BSAVE\"B.BIN\",&HC000,&HC123", "BSAVE\"B2.BIN\",&HC000,&HC1F8,&HC010", "BSAVE\"V.SC\",8192,8292,S", "BSAVE\"B3.BIN\",&HC000,&HC1F9",
        "BSAVE\"B.BIN\",&HC001,&HC001", "COPY\"P\"TO\"Q\"", "COPY\"B2.BIN\"TO\"P\"", "COPY\"P*.*\"TO\"X*.*\"", "NAME\"Q\"AS\"Q.NEW\"", "NAME\"X*\"AS\"Y*\"", "KILL\"B.BIN\"", "KILL\"*.ASC\"",
        "SAVE\"NEW\"", "BSAVE\"V2\",8192,8792,S", "COPY\"V2\"TO\"V2\"", "KILL\"*.BIN\"", "SAVE\"last.bas\",A", "KILL\"*.*\"", "SAVE\"AFTER\""]),
    "holes": ("holes", [
        "10 REM"+"Y" * 32, "SAVE\"P1\"", "OPEN\"F1\"FOR OUTPUT AS#1", "FORI=1TO60:PRINT#1,STRING$(60,65):NEXT", "CLOSE", "OPEN\"F07\"FOR APPEND AS#1", "FORI=1TO40:PRINT#1,STRING$(60,66):NEXT", "CLOSE",
        "KILL\"F0?\"", "SAVE\"P2\",A", "COPY\"F1\"TO\"F2\"", "OPEN\"R\"AS#1", "PUT#1,14", "CLOSE", "NAME\"F2\"AS\"F3\"", "KILL\"F1\"", "KILL\"RO\"", "KILL\"HID\"", "SAVE\"RO\"", "SAVE\"HID\"", "SAVE\"LABEL\"",
        "NAME\"RO\"AS\"RW\"", "COPY\"RO\"TO\"RC\"", "OPEN\"RO\"FOR APPEND AS#1", "CLOSE"]),
    "full": ("full", [
        "10 REM"+"Z" * 32, "SAVE\"P1\"", "OPEN\"BIG\"FOR OUTPUT AS#1", "FORI=1TO60:PRINT#1,STRING$(60,67):NEXT", "CLOSE", "SAVE\"P2\"", "KILL\"P1\"", "COPY\"F001\"TO\"P3\"", "BSAVE\"B1\",&HC000,&HD000",
        "KILL\"F002\"", "SAVE\"P4\"", "OPEN\"R\"AS#1", "PUT#1,90", "CLOSE", "OPEN\"F003\"FOR APPEND AS#1", "FORI=1TO60:PRINT#1,STRING$(60,68):NEXT", "CLOSE"]),
    "rootfull": ("rootfull", [
        "10 REM"+"Z" * 32, "SAVE\"P1\"", "OPEN\"BIG\"FOR OUTPUT AS#1", "CLOSE", "OPEN\"R\"AS#1", "CLOSE", "COPY\"F001\"TO\"P3\"", "BSAVE\"B1\",&HC000,&HC100", "KILL\"F002\"", "SAVE\"P4\"", "SAVE\"P5\"",
        "NAME\"P4\"AS\"P6\"", "SAVE\"F003\""]),
    "near": ("near", [x for k in range(5) for x in (f"OPEN\"G{k}\"FOR APPEND AS#1", "FORI=1TO7:PRINT#1,SPC(250);:NEXT", "CLOSE")]
             + ["OPEN\"G5\"AS#1", "PUT#1,12", "CLOSE", "SAVE\"N\""]),
    "sectors": ("short", [                      # a chain shorter than its file; characters that may not be in a name, and what is cut off
        "OPEN\"SHORT\"AS#1LEN=64", "GET#1,15", "GET#1,17", "GET#1,18", "CLOSE", "OPEN\"SHORT\"FOR INPUT AS#1", "FORI=1TO1050:A$=INPUT$(1,#1):NEXT", "CLOSE",
        "A$=DSKI$(0,1)", "DSKO$0,700", "A$=DSKI$(0,20)", "DSKO$0,701", "SAVE\"P\"", "DSKO$0,702", "A$=DSKI$(0,1440)", "DSKO$0,703", "DSKO$0,1450",
        "10 REM", "Q$=CHR$(34):Z$=CHR$(0):F$=CHR$(255)", "SAVE\"A\"", "SAVE\"C\"", "KILL\"A\"+Q$+\"B\"", "KILL\"A\"+Z$+\"B\"", "KILL\"A\"+Q$",
        "KILL\"A.\"+Z$", "KILL\"A:A\"+Q$+\"B\"", "NAME\"A\"+Q$+\"B\"AS\"D\"", "NAME\"C\"AS\"E\"+Q$+\"F\"", "NAME\"C\"AS\"E\"+Z$", "COPY\"A\"+Q$+\"B\"TO\"G\"", "COPY\"A\"TO\"H\"+Q$+\"I\"",
        "SAVE\"K\"+Q$+\"L\"", "BSAVE\"M\"+Z$+\"N\",&HC000,&HC001", "OPEN\"P\"+Q$FOR OUTPUT AS#1", "CLOSE", "FILES\"A\"+Q$", "KILL\"A:\"+Q$", "NAME\"C\"AS F$+\"C\"",
        "NAME\"C\"AS\"C\"+F$", "SAVE\"E.\"+F$+\"X\"", "KILL\"C\"+F$", "KILL\"A.BCD:E\"", "KILL\"A:A.BCD:E\"", "SAVE\"A B\"", "SAVE\"F.TXT\"+Q$",
        "SAVE\"LONGNAMEEXT\"+Z$", "KILL\"F.TXT\"+Z$+\"Y\"", "SAVE\"X+Y\"", "SAVE\" S\"", "SAVE\"S \"", "KILL\"A \"", "SAVE\"@:T\"", "KILL\"::\"", "COPY\"@:T\"TO\"A: .\"", "NAME\"@:T\"AS\"@:U\"", "KILL\"` :U\"", "KILL\"@:U\""]),
}
# (generation, group) whose data is not compared: the records of a random file that were never written hold whatever the machine had in
# memory. (On the first two generations only the rows where two originals agree are compared.)
UNWRITTEN = {("2p", "random"), ("r", "random")}


def _fat(img, n, v):
    for base in (512, 4 * 512):
        o = base + n * 3 // 2
        w = img[o] | img[o + 1] << 8
        w = (w & 0x000F | v << 4) if n & 1 else (w & 0xF000 | v)
        img[o], img[o + 1] = w & 255, w >> 8


def prepare(img, kind, add):
    """The disk of a kind; every data sector is filled with its own number first."""
    for s in range(14, 1440):
        img[s * 512:s * 512 + 512] = bytes([s & 255, s >> 8, 0xA5, 0x5A]) * 128
    if kind == "holes":                         # one-cluster files, every second one deleted; a read-only, a hidden file and a label
        for n in range(1, 13):
            add(img, f"F{n:02d}", "", bytes([64 + n]) * (700 + n))
        add(img, "RO", "", b"R" * 600)
        add(img, "HID", "", b"H" * 600)
        for n in range(112):
            e = 7 * 512 + 32 * n
            nm = bytes(img[e:e + 11]).decode("latin1").strip()
            if nm[:1] == "F" and nm[1:].isdigit() and int(nm[1:]) % 2 == 0:
                _fat(img, img[e + 26] | img[e + 27] << 8, 0)
                img[e] = 0xE5
            if nm == "RO":
                img[e + 11] = 1
            if nm == "HID":
                img[e + 11] = 2
            if nm == "":
                img[e:e + 12] = b"LABEL      \x08"
                break
    if kind == "short":                         # a file of 1100 bytes with one cluster
        add(img, "SHORT", "", b"x" * 1024)
        img[7 * 512 + 28:7 * 512 + 32] = (1100).to_bytes(4, "little")
    if kind == "full":                          # three clusters free
        for n in range(1, 11):
            add(img, f"F{n:03d}", "", bytes([64 + n]) * (1024 if n < 10 else 1024 * 701))
    if kind == "near":                          # files of one cluster that will grow, each with free clusters below and above it; the rest is taken
        for n in range(2, 715):
            _fat(img, n, 0xFFF)
        for k, (at, free) in enumerate(NEAR):
            e = 7 * 512 + 32 * k
            img[e:e + 32] = b"%-11s" % (b"G%d" % k) + b"\x20" + bytes(14) + at.to_bytes(2, "little") + (1024).to_bytes(4, "little")
            for n in free:
                _fat(img, n, 0)
    if kind == "rootfull":                      # 112 entries
        for n in range(1, 113):
            add(img, f"F{n:03d}", "", bytes([33 + n % 90]) * 10)
    return img
