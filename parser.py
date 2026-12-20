from fractions import Fraction

import mido
from music21 import chord, clef, key, meter, note, stream

DRUM_CHANNEL = 9  # General MIDI percussion channel (channel 10, 0-indexed)


def extract_notes(midi_file, include_drums=False):
    """Read a MIDI file and return its notes as a list of dicts sorted by onset.

    Each note: pitch (MIDI number), name (e.g. 'C4'), start_tick and duration_tick.
    """
    return extract_notes_from(mido.MidiFile(midi_file), include_drums)


def extract_notes_from(mid, include_drums=False):
    """Same as extract_notes, for an already-loaded mido.MidiFile."""
    notes = []

    for track in mid.tracks:
        tick = 0
        active = {}  # (channel, pitch) -> list of start ticks, handles overlapping repeats
        for msg in track:
            tick += msg.time  # msg.time is a delta in ticks when iterating a track
            if msg.type not in ('note_on', 'note_off'):
                continue
            if msg.channel == DRUM_CHANNEL and not include_drums:
                continue
            key = (msg.channel, msg.note)
            if msg.type == 'note_on' and msg.velocity > 0:
                active.setdefault(key, []).append(tick)
            elif active.get(key):  # note_off, or note_on with velocity 0
                start = active[key].pop(0)
                notes.append(_make_note(msg.note, start, tick))

        # Close any notes left hanging at the end of the track
        for (_, pitch), starts in active.items():
            for start in starts:
                notes.append(_make_note(pitch, start, tick))

    notes.sort(key=lambda n: (n['start_tick'], n['pitch']))
    return notes


def pitch_to_name(pitch):
    """MIDI number -> note name with octave, e.g. 60 -> 'C4', 70 -> 'Bb4' (middle C = C4)."""
    return f"{PITCH_NAMES[pitch % 12]}{pitch // 12 - 1}"


def _make_note(pitch, start, end):
    return {
        'pitch': pitch,
        'name': pitch_to_name(pitch),
        'start_tick': start,
        'duration_tick': end - start,
    }


# Krumhansl-Kessler key profiles, indexed from the tonic
MAJOR_PROFILE = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MINOR_PROFILE = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
PITCH_NAMES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']


def _correlation(a, b):
    mean_a, mean_b = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
    den = (sum((x - mean_a) ** 2 for x in a) * sum((y - mean_b) ** 2 for y in b)) ** 0.5
    return num / den if den else 0.0


def estimate_key(notes):
    """Estimate (tonic_pitch_class, mode) with the Krumhansl-Schmuckler algorithm.

    Builds a duration-weighted pitch-class histogram and picks the key whose
    profile correlates best with it. mode is 'major' or 'minor'.
    Key signatures in MIDI files are unreliable (often a default C), so the
    key is inferred from the notes themselves.
    """
    histogram = [0] * 12
    for n in notes:
        histogram[n['pitch'] % 12] += n['duration_tick']

    best = None
    for tonic in range(12):
        for mode, profile in (('major', MAJOR_PROFILE), ('minor', MINOR_PROFILE)):
            # Rotate the profile so index 0 lines up with pitch class `tonic`
            rotated = profile[-tonic:] + profile[:-tonic] if tonic else profile
            score = _correlation(histogram, rotated)
            if best is None or score > best[0]:
                best = (score, tonic, mode)
    return best[1], best[2]


def transpose_to_c(notes):
    """Transpose notes so a major key becomes C major and a minor key A minor.

    Both share the C-major scale. Mapping relative keys (e.g. Eb major / C minor)
    to the same shift also makes the result robust to the estimator confusing them.
    Moves by the smallest interval (-6..+5 semitones) to keep the register.
    Returns (transposed_notes, semitone_shift, (tonic, mode)).
    """
    tonic, mode = estimate_key(notes)
    major_tonic = tonic if mode == 'major' else (tonic + 3) % 12  # relative major
    shift = -major_tonic % 12
    if shift > 5:
        shift -= 12
    transposed = []
    for n in notes:
        pitch = min(127, max(0, n['pitch'] + shift))
        transposed.append({**n, 'pitch': pitch, 'name': pitch_to_name(pitch)})
    return transposed, shift, (tonic, mode)


def read_timing(midi_file):
    """Return (ticks_per_beat, 'N/D' time signature). Defaults to 4/4 if none is declared."""
    mid = mido.MidiFile(midi_file)
    for track in mid.tracks:
        for msg in track:
            if msg.type == 'time_signature':
                return mid.ticks_per_beat, f"{msg.numerator}/{msg.denominator}"
    return mid.ticks_per_beat, '4/4'


SPLIT_PITCH = 60  # middle C and above -> treble staff, below -> bass staff


def notes_to_musicxml(notes, ticks_per_beat, output_xml, time_signature='4/4',
                      key_signature='C', grid=4):
    """Write notes as a piano grand-staff MusicXML score.

    Sheet music needs note values, not ticks, so onsets and ends are snapped to a
    grid of 1/grid beats: grid=4 means 16th notes (no triplets).

    Chords follow the "starts together" rule (as in a hand-engraved score, where
    <chord/> marks notes that start with the previous one):
      - on each staff, notes starting on the same grid position form one sound;
      - each staff is a single line of sounds, one at a time: a sound lasts as long
        as its longest note but is cut off where the next sound starts;
      - a gap before the next sound is written as a rest.
    """
    score = stream.Score()
    staves = [
        (clef.TrebleClef(), [n for n in notes if n['pitch'] >= SPLIT_PITCH]),
        (clef.BassClef(), [n for n in notes if n['pitch'] < SPLIT_PITCH]),
    ]
    for staff_clef, staff_notes in staves:
        part = stream.Part()
        part.insert(0, staff_clef)
        part.insert(0, meter.TimeSignature(time_signature))
        part.insert(0, key.Key(key_signature))
        sounds = group_by_onset(staff_notes, ticks_per_beat, grid)
        position = 0  # in grid steps
        for onset, length, names in sounds:
            if onset > position:
                part.insert(Fraction(position, grid), note.Rest(quarterLength=Fraction(onset - position, grid)))
            pitches = [name.replace('b', '-') for name in names]  # music21 writes flats as '-'
            element = note.Note(pitches[0]) if len(pitches) == 1 else chord.Chord(pitches)
            element.quarterLength = Fraction(length, grid)
            part.insert(Fraction(onset, grid), element)
            position = onset + length
        score.insert(0, part)
    score.write('musicxml', fp=output_xml)
    return output_xml


def group_by_onset(notes, ticks_per_beat, grid=4):
    """Group notes that start on the same grid position into sounds.

    Returns a list of (onset, length, names) in grid steps, in time order, with no
    overlaps: length = longest note in the group (at least one step), cut off at
    the next sound's onset. names are sorted low to high, duplicates removed.
    """
    step = ticks_per_beat / grid
    groups = {}
    for n in notes:
        onset = round(n['start_tick'] / step)
        end = max(onset + 1, round((n['start_tick'] + n['duration_tick']) / step))
        group = groups.setdefault(onset, {'end': end, 'pitches': {}})
        group['end'] = max(group['end'], end)
        group['pitches'][n['pitch']] = n['name']

    onsets = sorted(groups)
    sounds = []
    for k, onset in enumerate(onsets):
        end = groups[onset]['end']
        if k + 1 < len(onsets):
            end = min(end, onsets[k + 1])
        pitches = groups[onset]['pitches']
        sounds.append((onset, end - onset, [pitches[p] for p in sorted(pitches)]))
    return sounds


def process_midi(midi_file, output_xml=None, include_drums=False, to_c=True):
    """Extract the note sequence from a MIDI file, optionally saving it as MusicXML.

    With to_c=True the notes are transposed to C major / A minor (see transpose_to_c).
    Returns the notes in playing order as dicts of pitch, name and duration_tick.
    start_tick is used internally (ordering, placing notes in the score) but not returned.
    """
    notes = extract_notes(midi_file, include_drums=include_drums)
    key_signature = None
    if to_c:
        notes, _, (_, mode) = transpose_to_c(notes)
        key_signature = 'C' if mode == 'major' else 'a'  # music21: lowercase = minor
    if output_xml:
        ticks_per_beat, time_signature = read_timing(midi_file)
        notes_to_musicxml(notes, ticks_per_beat, output_xml, time_signature,
                          key_signature or 'C')
    return [{k: v for k, v in n.items() if k != 'start_tick'} for n in notes]


def transcribe_midi(midi_file, include_drums=False):
    """Read a MIDI file back as sound objects, one list per track.

    Notes in a track that start on the same tick form one sound (a chord);
    a gap before the next sound becomes a rest. Durations are in beats
    (quarter notes) as fraction strings, e.g. '1/2', '1/3'.
    Returns {'ticks_per_beat': ..., 'tracks': [{'name': ..., 'sounds': [...]}, ...]}.
    Each sound: {'sound': 'C4.E4' | 'rest', 'names': [...], 'pitches': [...], 'duration': '1/2'}.
    """
    mid = mido.MidiFile(midi_file)
    tpb = mid.ticks_per_beat

    def beats(ticks):
        return str(Fraction(ticks, tpb))

    tracks = []
    for track_number, track in enumerate(mid.tracks):
        name = next((m.name for m in track if m.type == 'track_name'), f'track{track_number}')
        # Reuse extract_notes' pairing logic on this single track
        single = mido.MidiFile(ticks_per_beat=tpb)
        single.tracks.append(track)
        notes = extract_notes_from(single, include_drums)
        if not notes:
            continue

        groups = {}
        for n in notes:
            groups.setdefault(n['start_tick'], []).append(n)

        sounds, end_so_far = [], None
        for start in sorted(groups):
            group = sorted(groups[start], key=lambda n: n['pitch'])
            if end_so_far is not None and start > end_so_far:
                sounds.append({'sound': 'rest', 'names': [], 'pitches': [],
                               'duration': beats(start - end_so_far)})
            length = max(n['duration_tick'] for n in group)
            sounds.append({
                'sound': '.'.join(n['name'] for n in group),
                'names': [n['name'] for n in group],
                'pitches': [n['pitch'] for n in group],
                'duration': beats(length),
            })
            end_so_far = max(end_so_far or 0, start + length)
        tracks.append({'name': name, 'sounds': sounds})
    return {'ticks_per_beat': tpb, 'tracks': tracks}
