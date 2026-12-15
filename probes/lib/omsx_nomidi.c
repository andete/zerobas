/* Copyright (c) 2026 Joost Yervante Damad
 * SPDX-License-Identifier: BSD-2-Clause
 *
 * Loaded into openMSX on macOS (DYLD_INSERT_LIBRARIES, set by omsx_preflight.guarded) so that its
 * MIDI device scan at startup finds no devices without asking CoreMIDI.
 *
 * openMSX counts the CoreMIDI sources and destinations while it starts. The first CoreMIDI call
 * in a process connects to the system MIDI server and waits for its reply; about once every
 * 5 s of launching that reply takes 5.7 s, with openMSX asleep the whole time (sampled stack:
 * MIDIGetNumberOfSources -> MIDIProcessXPC::Initialize -> mach_msg). A probe that starts
 * hundreds of short emulator runs spent about half its wall time there. No probe uses MIDI, so
 * the two counts answer 0 here and CoreMIDI is never initialised.
 */
#include <CoreMIDI/CoreMIDI.h>

static ItemCount zb_no_devices(void) { return 0; }

__attribute__((used)) static const struct { const void *replacement; const void *original; }
    zb_interpose[] __attribute__((section("__DATA,__interpose"))) = {
    { (const void *)zb_no_devices, (const void *)MIDIGetNumberOfSources },
    { (const void *)zb_no_devices, (const void *)MIDIGetNumberOfDestinations },
};
