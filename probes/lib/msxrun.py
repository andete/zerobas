#!/usr/bin/env python3
# Copyright (c) 2026 Joost Yervante Damad
# SPDX-License-Identifier: BSD-2-Clause
"""msxrun -- start openMSX for a test: with a script, or with lines that are typed one after the other.

    start(machine, script, disks={"a": disk({"T.BAS": text})}, ...)    -> Run(out, messages, disks, printer)
    session(machine, ["FILES", 'RUN"T.BAS"'], disks=..., ...)          -> Session(screens, messages, disks, printer, notes)
    sessions(machine, [[...], [...]], disks=..., ...)                  -> a Session for each, with one start of openMSX

MACHINE may name extensions: "Philips_VG_8020+Sony_HBD-F1", or as a list when the machine's own name has a "+". A disk is given as its bytes or as the path of an image; every run works on a copy, and
`disks` gives it back as the machine left it. disk(files) makes one of 720 KB. `printer` is what the machine printed, as bytes.

A session answers the question for the date and types a line as soon as the prompt is back: `Ok`, `A>` or `A:\\>` at the bottom of a screen that has
stopped changing, with nothing left in the keyboard buffer; a line that doesn't show on the screen is typed once more; after a program line (a number and a word) it doesn't wait for a prompt. A line that ends in a question gets no prompt: the next one is typed when the screen has
not changed for `silent` seconds, which must be longer than any line works without showing anything. "~" in front of a line: these keys, without Enter. "!" in front: a command for openMSX, such as "!diska eject";
what a script of the test's own passes to `mr_note TEXT` comes back as `notes`.

CLEAN-ROOM: it reads the text screen, and the two pointers of the keyboard buffer; no breakpoint, no register, no ROM.
"""
import collections
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, "probes", "disk")]
import omsx_preflight  # noqa: E402
import omsx_repl  # noqa: E402
from disk_probe_bdos import fat12_add  # noqa: E402

Run = collections.namedtuple("Run", "out messages disks printer")
Session = collections.namedtuple("Session", "screens messages disks printer notes")
SETTINGS = "set save_settings_on_exit false\nset renderer none\nset throttle off\n"
# without the functions min() and max(): the openMSX of a Linux distribution may lack the Tcl library they come from
SESSION = r"""
set ::groups [list %(groups)s]
set ::lines [lindex $::groups 0]; set ::g 0
set ::n -1; set ::rest ""; set ::last ""; set ::since 0; set ::typed 0; set ::dated 0; set ::again 0; set ::notes ""; set ::began 0
# mr_step answers the date question; omsx_preflight's answer would be a second RETURN, which can stay behind as a waiting key.
# It is defined after this script and looks for the first time at 0.1 s.
after time 0.05 { proc ::__zb_dateans {n} {} }
proc mr_note {text} { append ::notes $text }
proc mr_end {} {
  puts $::out "=== notes"; puts $::out $::notes; puts $::out "=== end"; flush $::out
  if {$::n < 0 || [incr ::g] == [llength $::groups]} { close $::out; exit; return }          ;# openMSX's exit returns
  # the next session: the machine as it was at its first prompt, with disks nobody wrote on
  loadstate $::dir/first
  foreach drive [list %(drives)s] { file copy $::dir/$drive.new $::dir/$drive$::g.dsk; disk$drive $::dir/$drive$::g.dsk }
  set ::lines [lindex $::groups $::g]
  set ::n -1; set ::rest ""; set ::last ""; set ::again 0; set ::notes ""
  set ::typed [machine_info time]; set ::since $::typed; set ::began $::typed
  after time 0.1 mr_look
}
proc mr_screen {} { if {[catch {get_screen} s]} { set s "" }; return $s }
proc mr_prompt {s} {
  set row ""
  foreach x [split $s "\n"] {
    set x [string trim [regsub -all {[^ -~]} $x " "]]
    if {$x ne "" && ![string match "color *" $x]} { set row $x }
  }
  return [regexp {^(Ok|[A-H](:[^ ]*)?>_?)$} $row]
}
proc mr_taken {} { expr {[debug read_block memory 0xF3F8 2] eq [debug read_block memory 0xF3FA 2]} }
# nothing on the screen changed since the line was typed
proc mr_unseen {} { expr {$::n >= 0 && $::since < $::typed && [string match "?*\r" [lindex $::lines $::n]] && ![string match "!*" [lindex $::lines $::n]]} }
proc mr_look {} { if {[catch mr_step e]} { puts stderr "the script failed: $e"; mr_end } }
proc mr_step {} {
  set t [machine_info time]
  set s [mr_screen]
  if {$s ne $::last} { set ::last $s; set ::since $t }
  set quiet [expr {$t - ($::since > $::typed ? $::since : $::typed)}]
  if {$::n < 0 && !$::dated && [regexp -nocase {enter date|current date|\u65e5\u4ed8} $s]} { set ::dated 1; __key "\r"; set ::typed $t }
  if {$t - $::began > %(limit)s} { puts $::out "=== limit"; puts $::out $s; mr_end; return }
  if {$::rest ne "" && [mr_taken]} {
    # the keyboard buffer holds 39 keys
    __key [string range $::rest 0 37]
    set ::rest [string range $::rest 38 end]
    set ::typed $t
  } elseif {[mr_taken] && $quiet >= 1 && !$::again && [mr_unseen]} {
    # a machine with many interfaces shows its prompt before it is ready, and drops the keys
    set ::again 1
    set ::rest [lindex $::lines $::n]
  } elseif {[mr_taken] && (($quiet >= 0.4 && ![mr_unseen] && ([mr_prompt $s] || ($::n >= 0 && [regexp {^[0-9]+ *[A-Za-z?']} [lindex $::lines $::n]]))) || ($::n >= 0 && $quiet >= %(silent)s))} {
    if {$::n >= 0} { puts $::out "=== $::n"; puts $::out $s } elseif {$::g == 0 && [llength $::groups] > 1} {
      savestate $::dir/first
      foreach drive [list %(drives)s] { file copy $::dir/$drive.dsk $::dir/$drive.new }
    }
    incr ::n; set ::again 0
    if {$::n == [llength $::lines]} { mr_end; return }
    set line [lindex $::lines $::n]
    if {[string index $line 0] eq "!"} { uplevel #0 [string range $line 1 end] } else { set ::rest $line }
    set ::typed $t
  }
  # a line that runs for minutes is looked at less often
  set next [expr {($t - $::typed) / 20}]
  after time [expr {$next < 0.1 ? 0.1 : $next > 2 ? 2 : $next}] mr_look
}
after time 1 mr_look
"""


def disk(files, base=None):
    """A disk image with these files, {"NAME.EXT": bytes or text}, on a copy of `base` (default: an empty disk of 720 KB). A text gets
    the line ends and the end mark of an MSX text file."""
    with open(base or os.path.join(ROOT, "disk", "empty720.dsk"), "rb") as f:
        image = bytearray(f.read())
    for name, data in files.items():
        stem, _, ext = name.upper().partition(".")
        if isinstance(data, str):
            data = (data.rstrip("\n").replace("\n", "\r\n") + "\r\n\x1a").encode("latin-1")
        fat12_add(image, stem, ext, data)
    return bytes(image)


def start(machine, script, disks=None, tape=None, args=(), timeout=120):
    """One run. The script writes to the open channel $::out and ends openMSX itself with `exit`."""
    name, *extensions = machine.split("+") if isinstance(machine, str) else machine
    with tempfile.TemporaryDirectory(prefix="msxrun_") as d:
        head = SETTINGS + f"set ::dir {{{d}}}; set ::out [open {{{d}/out}} w]\nfconfigure $::out -encoding utf-8\n" + omsx_repl.key_proc()
        head += f"catch {{ set printerlogfilename {{{d}/printer}}; plug printerport logger }}\n"
        for drive, image in (disks or {}).items():
            if isinstance(image, str):
                with open(image, "rb") as f:
                    image = f.read()
            with open(f"{d}/{drive}.dsk", "wb") as f:
                f.write(image)
            head += f"disk{drive} {{{d}/{drive}.dsk}}\n"
        cmd = [omsx_preflight.find_omsx(), "-machine", name, *(x for e in extensions for x in ("-ext", e)), *args]
        if tape is not None:
            with open(d + "/tape.cas", "wb") as f:
                f.write(tape)
            cmd += ["-cassetteplayer", d + "/tape.cas"]
        with open(d + "/script", "w", encoding="utf-8") as f:
            f.write(head + script)
        try:
            ended = subprocess.run(omsx_preflight.guarded([*cmd, "-script", d + "/script"]), stdin=subprocess.DEVNULL, capture_output=True,
                                   timeout=timeout)
            messages = ended.stderr.decode(errors="replace")
            if ended.returncode:
                messages += f"\nopenMSX ended with code {ended.returncode}\n"
        except subprocess.TimeoutExpired as e:
            messages = f"openMSX did not finish in {timeout} seconds; it said: {(e.stderr or b'').decode(errors='replace')[-1500:]}\n"
        out = ""
        if os.path.exists(d + "/out"):
            with open(d + "/out", encoding="utf-8", errors="replace") as f:
                out = f.read()
        printer, back = b"", {}
        if os.path.exists(d + "/printer"):
            with open(d + "/printer", "rb") as f:
                printer = f.read()
        for drive in disks or {}:
            with open(f"{d}/{drive}.dsk", "rb") as f:
                back[drive] = f.read()
    return Run(out, messages, back, printer)


def quoted(keys):
    """as a word of Tcl between double quotes"""
    return '"' + "".join("\\" + c if c in '\\"$[]{}' else c for c in keys).replace("\r", "\\r") + '"'


def session(machine, lines, **more):
    """The screen after each line, as a list of rows; fewer than there are lines when the time was up. `before`: Tcl that runs at the start."""
    return sessions(machine, [lines], **more)[0]


def sessions(machine, groups, silent=6, limit=300, before="", **more):
    """A session for each list of lines, all with one openMSX: each starts with the machine as it was at its first prompt, and with its disks as they
    were given. `limit` holds for each. `disks` is what the first one left; `messages` and `printer` are those of all together."""
    keys = [[x[1:] if x.startswith("~") else x if x.startswith("!") else x + "\r" for x in lines] for lines in groups]
    script = SESSION % {"groups": " ".join("[list %s]" % " ".join(map(quoted, x)) for x in keys), "silent": silent, "limit": limit,
                        "drives": " ".join(more.get("disks") or ())}
    got = start(machine, before + script, **more)
    done, whole = [], got.out.split("=== end\n")[:-1]
    if len(groups) > 1 and len(whole) < len(groups):
        # openMSX itself stopped: what is missing runs again, each with a start of its own
        print(f"msxrun: {machine}: {len(whole)} of {len(groups)} sessions came back, the others run again alone; {got.messages.strip()[-400:]}", file=sys.stderr)
        redo = [sessions(machine, [lines], silent, limit, before, **more)[0] for lines in groups[len(whole):]]
        groups = groups[:len(whole)]
    else:
        redo, whole = [], whole or [got.out]
    for lines, said in zip(groups, whole):
        screens, messages = [], got.messages
        text, _, notes = said.partition("=== notes\n")
        for part in text.split("=== ")[1:]:
            how, _, text = part.partition("\n")
            if how == "limit":
                messages += f"\nnot done after {limit} s, {len(screens)} of {len(lines)} lines; the screen:\n{text}"
            else:
                screens.append(text.rstrip("\n").split("\n"))
        done.append(Session(screens, messages, got.disks, got.printer, notes[:-1]))
    return done + redo
