#!/usr/bin/env python3
"""
Hand-transcription of the "Kiss of Death" (Mika Nakashima) lead-sheet image
into a Standard MIDI File.

Source: a lead sheet photo -- treble melody + chord symbols, tempo qtr=122,
4/4, key of A major (3 sharps), modulating in the final system (Bb / C).

This is a GOOD-FAITH transcription read off a compressed image: chords and the
overall melodic contour are faithful, but individual melody notes in busy bars
are approximate. Arrangement: melody + chords + bass + light drums.

Zero dependencies. Run:  python3 kiss_of_death.py  ->  kiss_of_death.mid
"""

import struct

TPQ = 480              # ticks per quarter
BPM = 122
BAR = TPQ * 4
S16 = TPQ // 4         # ticks per sixteenth

# --------------------------------------------------------------------------
# MIDI encoding (same zero-dep helpers used in generate_song.py)
# --------------------------------------------------------------------------

def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def build_track(events, name=None, program=None, channel=0):
    data = bytearray()
    if name:
        data.extend(vlq(0)); data.extend(b'\xFF\x03' + vlq(len(name)) + name.encode('ascii', 'replace'))
    if program is not None:
        data.extend(vlq(0)); data.append(0xC0 | (channel & 0x0F)); data.append(program & 0x7F)
    events = sorted(events, key=lambda e: (e[0], 0 if not e[1] else 1))
    last = 0
    for tick, is_on, pitch, vel in events:
        data.extend(vlq(tick - last)); last = tick
        data.append((0x90 if is_on else 0x80) | (channel & 0x0F))
        data.append(pitch & 0x7F); data.append(vel & 0x7F)
    data.extend(vlq(0)); data.extend(b'\xFF\x2F\x00')
    return b'MTrk' + struct.pack('>I', len(data)) + bytes(data)


def tempo_track(bpm):
    data = bytearray()
    nm = b'Kiss of Death'
    data.extend(vlq(0)); data.extend(b'\xFF\x03' + vlq(len(nm)) + nm)
    mpqn = int(60_000_000 / bpm)
    data.extend(vlq(0)); data.extend(b'\xFF\x51\x03' + struct.pack('>I', mpqn)[1:])
    data.extend(vlq(0)); data.extend(b'\xFF\x2F\x00')
    return b'MTrk' + struct.pack('>I', len(data)) + bytes(data)


def write_midi(path, note_tracks, bpm):
    tracks = [tempo_track(bpm)]
    for t in note_tracks:
        tracks.append(build_track(t.events, t.name, t.program, t.channel))
    with open(path, 'wb') as f:
        f.write(b'MThd' + struct.pack('>IHHH', 6, 1, len(tracks), TPQ))
        for t in tracks:
            f.write(t)


class Part:
    def __init__(self, name, program, channel):
        self.name, self.program, self.channel, self.events = name, program, channel, []

    def note(self, start, dur, pitch, vel=90):
        if pitch is None:
            return
        self.events.append((start, True, pitch, vel))
        self.events.append((start + max(1, dur - 2), False, pitch, 0))


# --------------------------------------------------------------------------
# Transcribed material  (MIDI: C4=60, A4=69)
# --------------------------------------------------------------------------
# Melody per bar as (start_16th, dur_16th, midi_pitch).  Read off the image;
# contour & rhythm follow the notation, pitches snapped to A major / the chord.
MELODY = {
    1:  [(0, 3, 76), (4, 2, 73), (6, 2, 72), (8, 4, 69), (12, 4, 64)],
    2:  [(0, 2, 74), (2, 2, 76), (4, 4, 78), (8, 2, 76), (10, 2, 73), (12, 4, 74)],
    3:  [(0, 3, 76), (4, 3, 73), (8, 2, 71), (10, 2, 69), (12, 4, 68)],
    4:  [(0, 2, 69), (2, 2, 71), (4, 2, 73), (6, 2, 76), (8, 4, 78), (12, 4, 73)],
    5:  [(0, 4, 74), (4, 2, 73), (6, 2, 71), (8, 4, 69), (12, 4, 66)],
    6:  [(0, 2, 64), (2, 2, 68), (4, 2, 71), (6, 2, 73), (8, 4, 76), (12, 2, 73), (14, 2, 71)],
    # bar 7: run of repeated high notes with ties in the image
    7:  [(0, 2, 81), (2, 2, 81), (4, 2, 80), (6, 2, 81), (8, 2, 79), (10, 2, 76), (12, 4, 73)],
    8:  [(0, 3, 78), (4, 2, 76), (6, 2, 74), (8, 3, 73), (12, 2, 73), (14, 2, 72)],
    9:  [(0, 2, 81), (2, 2, 81), (4, 2, 79), (6, 2, 76), (8, 4, 73), (12, 4, 69)],
    # ---- modulation (flat appears; Bb / C) ----
    10: [(0, 3, 82), (4, 2, 82), (6, 2, 81), (8, 2, 77), (10, 2, 74), (12, 4, 82)],
    11: [(0, 2, 72), (2, 2, 76), (4, 2, 79), (6, 2, 81), (8, 4, 84), (12, 4, 79)],
    12: [(0, 3, 79), (4, 2, 76), (6, 2, 72), (8, 4, 74), (12, 4, 76)],
    13: [(0, 4, 72), (4, 4, 76), (8, 8, 81)],
}

# Chord voicings (low register block chords).  Bar 8 splits into 3 chords.
CH = {
    'E':     [52, 56, 59],          # E  G# B
    'Dmaj7': [50, 54, 57, 61],      # D  F# A  C#
    'E13':   [52, 56, 59, 61],      # E  G# B  C#(13)
    'F#m':   [54, 57, 61],          # F# A  C#
    'A':     [57, 61, 64],          # A  C# E
    'Bb':    [58, 62, 65],          # Bb D  F
    'C':     [48, 52, 55],          # C  E  G
}
# root note (for bass) per chord
ROOT = {'E': 40, 'Dmaj7': 38, 'E13': 40, 'F#m': 42, 'A': 45, 'Bb': 46, 'C': 48}

# One chord label per bar (bar 8 handled specially below).
BARCH = {1: 'E', 2: 'Dmaj7', 3: 'E', 4: 'E13', 5: 'Dmaj7', 6: 'E', 7: 'E13',
         8: 'F#m', 9: 'A', 10: 'Bb', 11: 'C', 12: 'C', 13: 'E'}

TOTAL_BARS = 13


def main():
    melody = Part('Melody', 73, 0)   # flute-ish lead
    chords = Part('Chords', 0, 1)    # piano
    bass   = Part('Bass',  33, 2)    # fingered bass
    drums  = Part('Drums',  0, 9)    # channel 10

    KICK, SNARE, CLHAT = 36, 38, 42

    for bar in range(1, TOTAL_BARS + 1):
        base = (bar - 1) * BAR

        # --- melody ---
        for s, d, p in MELODY[bar]:
            melody.note(base + s * S16, d * S16, p, 96)

        # --- chords + bass, with bar 8 split F#m | E | A ---
        if bar == 8:
            segs = [('F#m', 0, 8), ('E', 8, 4), ('A', 12, 4)]
        else:
            segs = [(BARCH[bar], 0, 16)]
        for name, start, length in segs:
            # gentle two-hit chord comp within the segment
            hits = [start] if length <= 4 else [start, start + length // 2]
            for h in hits:
                for v in CH[name]:
                    chords.note(base + h * S16, (length // len(hits)) * S16, v, 68)
            # bass: root on the segment's downbeat + a fifth midway on long segs
            r = ROOT[name]
            bass.note(base + start * S16, (length // 2) * S16, r, 100)
            if length >= 8:
                bass.note(base + (start + length // 2) * S16, (length // 2) * S16, r, 88)

        # --- drums: backbeat, eighth hats; fill before the modulation (end bar 9) ---
        if bar < TOTAL_BARS:
            drums.note(base + 0 * TPQ, S16 * 2, KICK, 104)
            drums.note(base + 2 * TPQ, S16 * 2, KICK, 100)
            drums.note(base + 1 * TPQ, S16 * 2, SNARE, 100)
            drums.note(base + 3 * TPQ, S16 * 2, SNARE, 100)
            for i in range(8):
                drums.note(base + i * (S16 * 2), S16, CLHAT, 62)
            if bar == 9:  # snare fill into the key change
                for k in range(4):
                    drums.note(base + S16 * (12 + k), S16, SNARE, 84 + k * 6)
        else:  # final bar: crash-ish + let it ring
            drums.note(base, S16 * 2, KICK, 108)
            drums.note(base, S16 * 2, SNARE, 96)

    write_midi('kiss_of_death.mid', [melody, chords, bass, drums], BPM)

    secs = TOTAL_BARS * BAR / TPQ * (60.0 / BPM)
    print(f"Wrote kiss_of_death.mid : {TOTAL_BARS} bars, ~{secs:.1f}s at {BPM} BPM, "
          f"4 tracks (melody / chords / bass / drums).")


if __name__ == '__main__':
    main()
