#!/usr/bin/env python3
"""
Generate a ~1 minute MIDI song blending three influences (equal parts):

  * Carpenter Brut - Enraged (Furi OST)   -> darksynth: driving 16th arps,
                                             pulsing minor bass, aggressive lead
  * Elwynn Forest theme (World of Warcraft) -> pastoral flute melody, flowing
  * The Box - Roddy Ricch                  -> trap: 808 sub, half-time kick/snare,
                                             triplet hi-hat rolls, minor piano riff

Zero dependencies -- writes a Standard MIDI File (Format 1) by hand.
Run:  python3 generate_song.py   ->   blend_1min.mid

Key: A minor.  Tempo: 112 BPM.  Chord loop: Am - F - C - G  (i VI III VII).
"""

import struct

TPQ = 480          # ticks per quarter note
BPM = 112
BAR = TPQ * 4      # ticks per 4/4 bar

# ---------------------------------------------------------------------------
# MIDI encoding helpers
# ---------------------------------------------------------------------------

def vlq(n):
    """Variable-length quantity encoding used for MIDI delta times."""
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def build_track(events, name=None, program=None, channel=0):
    """events: list of (tick, is_on, pitch, velocity). Returns an MTrk chunk."""
    data = bytearray()

    def meta(delta, mtype, payload):
        data.extend(vlq(delta))
        data.extend(b'\xFF' + bytes([mtype]) + vlq(len(payload)) + payload)

    # Track name meta
    if name:
        meta(0, 0x03, name.encode('ascii', 'replace'))

    # Program change (instrument)
    if program is not None:
        data.extend(vlq(0))
        data.append(0xC0 | (channel & 0x0F))
        data.append(program & 0x7F)

    # Sort events: at the same tick emit note-offs before note-ons so that
    # a re-struck note doesn't get killed by the previous note's off.
    events = sorted(events, key=lambda e: (e[0], 0 if not e[1] else 1))
    last = 0
    for tick, is_on, pitch, vel in events:
        delta = tick - last
        last = tick
        data.extend(vlq(delta))
        status = (0x90 if is_on else 0x80) | (channel & 0x0F)
        data.append(status)
        data.append(pitch & 0x7F)
        data.append(vel & 0x7F)

    # End of track
    data.extend(vlq(0))
    data.extend(b'\xFF\x2F\x00')
    return b'MTrk' + struct.pack('>I', len(data)) + bytes(data)


def tempo_track(bpm):
    """A conductor track holding the tempo meta event."""
    data = bytearray()
    data.extend(vlq(0))
    data.extend(b'\xFF\x03' + vlq(4) + b'Song')          # track name
    mpqn = int(60_000_000 / bpm)                         # microseconds/quarter
    data.extend(vlq(0))
    data.extend(b'\xFF\x51\x03' + struct.pack('>I', mpqn)[1:])
    data.extend(vlq(0))
    data.extend(b'\xFF\x2F\x00')
    return b'MTrk' + struct.pack('>I', len(data)) + bytes(data)


def write_midi(path, note_tracks, bpm):
    tracks = [tempo_track(bpm)]
    for t in note_tracks:
        tracks.append(build_track(t['events'], t.get('name'),
                                  t.get('program'), t.get('channel', 0)))
    header = b'MThd' + struct.pack('>IHHH', 6, 1, len(tracks), TPQ)
    with open(path, 'wb') as f:
        f.write(header)
        for t in tracks:
            f.write(t)


# ---------------------------------------------------------------------------
# A tiny note collector
# ---------------------------------------------------------------------------

class Part:
    def __init__(self, name, program, channel):
        self.name = name
        self.program = program
        self.channel = channel
        self.events = []

    def note(self, start, dur, pitch, vel=90):
        if pitch is None:
            return
        self.events.append((start, True, pitch, vel))
        self.events.append((start + max(1, dur - 2), False, pitch, 0))


# ---------------------------------------------------------------------------
# Musical material.  MIDI note numbers: A4=69, C4=60.  A minor scale.
# ---------------------------------------------------------------------------

# Chord roots and chord tones for Am - F - C - G (one chord per bar)
CHORDS = {
    'Am': dict(root=45, tones=[45, 48, 52, 57, 60, 64]),   # A C E ...
    'F':  dict(root=41, tones=[41, 45, 48, 53, 57, 60]),   # F A C ...
    'C':  dict(root=36, tones=[36, 40, 43, 48, 52, 55]),   # C E G ...
    'G':  dict(root=43, tones=[43, 47, 50, 55, 59, 62]),   # G B D ...
}
PROG = ['Am', 'F', 'C', 'G']

# Carpenter Brut style 16th-note arpeggio: indices into the chord's tone list
ARP_16 = [0, 2, 3, 4, 3, 2, 3, 4, 5, 4, 3, 2, 3, 4, 3, 2]

# Elwynn-style flute motif per chord (scale-degree pitches, one bar each).
# Flowing, mostly stepwise, lands on chord tones. (start_16th, dur_16ths, pitch)
FLUTE = {
    'Am': [(0, 4, 69), (4, 2, 72), (6, 2, 71), (8, 4, 69), (12, 4, 67)],
    'F':  [(0, 4, 65), (4, 2, 69), (6, 2, 68), (8, 4, 72), (12, 4, 69)],
    'C':  [(0, 4, 72), (4, 2, 71), (6, 2, 69), (8, 4, 67), (12, 4, 72)],
    'G':  [(0, 6, 74), (6, 2, 72), (8, 4, 71), (12, 4, 67)],
}

# The Box style piano riff: syncopated minor arpeggio (start_16th, dur, tone_idx)
PIANO = [(0, 3, 2), (3, 3, 3), (6, 2, 4), (10, 3, 3), (13, 3, 2)]

# Trap hi-hat pattern with rolls: list of (start_16th, subdivisions)
# subdivisions=1 normal 16th, =3 triplet roll within that 16th slot
HAT = [(i, 3 if i in (7, 15) else 1) for i in range(16)]


# ---------------------------------------------------------------------------
# Build the song
# ---------------------------------------------------------------------------

def main():
    arp   = Part('Synth Arp',  81, 0)   # sawtooth lead
    flute = Part('Flute Lead', 73, 1)   # flute
    bass  = Part('808 Bass',   38, 2)   # synth bass
    piano = Part('Piano Riff',  4, 3)   # electric piano
    drums = Part('Drums',       0, 9)   # channel 10 (index 9)

    S16 = TPQ // 4                      # ticks per 16th note

    # Section layout by bar index -> which layers are active + intensity flags
    # 0-3 intro | 4-11 A (forest+trap) | 12-19 B (darksynth drop) | 20-23 A' | 24-27 outro
    def chord_for(bar):
        return PROG[bar % 4]

    total_bars = 28

    for bar in range(total_bars):
        base = bar * BAR
        name = chord_for(bar)
        ch = CHORDS[name]
        root = ch['root']
        tones = ch['tones']

        intro   = bar < 4
        secA     = 4 <= bar < 12
        secB     = 12 <= bar < 20        # darksynth drop
        secAp    = 20 <= bar < 24
        outro    = bar >= 24

        # ----- Synth arp (Carpenter Brut) -----
        # Active everywhere except the very last outro bar; louder/octave-up in drop.
        if not (outro and bar >= 26):
            oct_shift = 12 if secB else 0
            vel = 104 if secB else (70 if intro else 84)
            for i, idx in enumerate(ARP_16):
                pitch = tones[idx % len(tones)] + 12 + oct_shift
                arp.note(base + i * S16, S16, pitch, vel)

        # ----- Bass / 808 (Roddy sub + Carpenter Brut pulse) -----
        if secB:
            # driving darksynth 8th-note pulse on the root
            for i in range(8):
                bass.note(base + i * (S16 * 2), S16 * 2, root - 12, 100)
        elif secA or secAp:
            # trap 808: long sub root + a slide-ish second hit
            bass.note(base, S16 * 6, root - 12, 108)
            bass.note(base + S16 * 8, S16 * 6, root - 12, 100)
        elif intro and bar >= 2:
            bass.note(base, S16 * 12, root - 12, 84)

        # ----- Piano riff (The Box) -----
        if intro or secA or secAp:
            pvel = 78 if intro else 90
            for start, dur, ti in PIANO:
                piano.note(base + start * S16, dur * S16,
                           tones[ti % len(tones)], pvel)

        # ----- Flute melody (Elwynn) -----
        if secA or secAp:
            for start, dur, pitch in FLUTE[name]:
                flute.note(base + start * S16, dur * S16, pitch, 88)
        elif secB and bar % 2 == 1:
            # sparse call answering the aggressive synth
            flute.note(base, S16 * 4, FLUTE[name][0][2] + 12, 96)
            flute.note(base + S16 * 8, S16 * 4, FLUTE[name][-1][2] + 12, 96)
        elif outro:
            # gentle fade line
            if bar == 24 or bar == 25:
                for start, dur, pitch in FLUTE[name][:3]:
                    flute.note(base + start * S16, dur * S16, pitch, 72)

        # ----- Drums -----
        KICK, SNARE, CLHAT, OPHAT = 36, 38, 42, 46
        if intro and bar >= 1:
            # just a soft closed hat pulse building up
            for i in range(0, 16, 2):
                drums.note(base + i * S16, S16, CLHAT, 60)
            if bar == 3:
                drums.note(base + S16 * 12, S16 * 2, SNARE, 90)  # fill into A

        if secA or secAp:
            # Half-time trap groove: kick on 1 (+ syncopated), snare on beat 3
            drums.note(base + 0, S16 * 2, KICK, 112)
            drums.note(base + S16 * 6, S16 * 2, KICK, 100)
            drums.note(base + S16 * 11, S16 * 2, KICK, 96)
            drums.note(base + S16 * 8, S16 * 2, SNARE, 110)   # backbeat (beat 3)
            # triplet/16th hi-hat rolls
            for start, sub in HAT:
                if sub == 1:
                    drums.note(base + start * S16, S16, CLHAT, 66)
                else:
                    step = S16 // sub
                    for k in range(sub):
                        drums.note(base + start * S16 + k * step, step,
                                   CLHAT, 72 - k * 4)

        if secB:
            # Darksynth: four-on-the-floor kick, snare backbeats, open hats offbeat
            for i in range(4):
                drums.note(base + i * TPQ, S16 * 2, KICK, 115)
            drums.note(base + TPQ, S16 * 2, SNARE, 105)
            drums.note(base + TPQ * 3, S16 * 2, SNARE, 105)
            for i in range(8):
                drums.note(base + i * (S16 * 2) + S16, S16, OPHAT, 70)
            if bar == 19:
                # crash-ish fill (use snare rolls) into A'
                for k in range(4):
                    drums.note(base + S16 * (12 + k), S16, SNARE, 90 + k * 6)

        if outro:
            if bar < 26:
                drums.note(base + 0, S16 * 2, KICK, 96)
                drums.note(base + S16 * 8, S16 * 2, SNARE, 90)
                for i in range(0, 16, 2):
                    drums.note(base + i * S16, S16, CLHAT, 58)

    # Final sustained Am chord (tag) on the last bar for a clean landing.
    last_base = (total_bars - 1) * BAR
    for p in (45, 48, 52, 57):
        piano.note(last_base, BAR - S16, p, 80)
    bass.note(last_base, BAR - S16, 33, 96)          # low A
    flute.note(last_base, BAR - S16, 69, 78)

    tracks = [p.__dict__ for p in (arp, flute, bass, piano, drums)]
    write_midi('blend_1min.mid', tracks, BPM)

    # Report
    total_ticks = total_bars * BAR
    seconds = total_ticks / TPQ * (60.0 / BPM)
    print(f"Wrote blend_1min.mid : {total_bars} bars, "
          f"~{seconds:.1f}s at {BPM} BPM, 5 instrument tracks.")


if __name__ == '__main__':
    main()
