"""Experiment: one Markov chain for the whole piece, no treble/bass split.

Notes from one instrument track (TRACK; None = every track except drums, which
stacks the whole band into huge chords) that start on the same 16th position form
one sound, a note or a chord, so exactly one sound is played at a time.
State = (sound, duration in beats), with one initial vector and one transition matrix.

Outputs: single_generated.mid, single_generated.json, single_model.html
"""
from fractions import Fraction

import mido
import numpy as np

from markov import build_markov_model, generate, save_midi
from parser import extract_notes, extract_notes_from, group_by_onset, pitch_to_name, read_timing, transpose_to_c
from report import save_report

MIDI_FILE = "corpus/MIDI/2_of_a_kind_jp.mid"
TRACK = "lead"  # track name to model, or None for all tracks together
GRID = 4        # 16th-note grid, no triplets
N_BEATS = 64    # length of the generated piece
SEED = None     # set to a printed seed to regenerate that piece


def to_sequence(notes, ticks_per_beat, grid=GRID):
    """Notes -> [(sound, duration), ...] with rests filling the gaps between sounds."""
    sequence, position = [], None
    for onset, length, names in group_by_onset(notes, ticks_per_beat, grid):
        if position is not None and onset > position:
            sequence.append(('rest', str(Fraction(onset - position, grid))))
        sequence.append(('.'.join(names), str(Fraction(length, grid))))
        position = onset + length
    return sequence


def track_notes(midi_file, track_name):
    """Notes of the named track only (None = all tracks), transposed to C major / A minor.

    The key is estimated from the whole piece, which is more reliable than from one
    instrument, and the same shift is applied to the chosen track.
    """
    _, shift, _ = transpose_to_c(extract_notes(midi_file))
    if track_name is None:
        notes = extract_notes(midi_file)
    else:
        mid = mido.MidiFile(midi_file)
        tracks = [t for t in mid.tracks if t.name.strip().lower() == track_name.lower()]
        if not tracks:
            raise ValueError(f"no track named {track_name!r}; tracks: {[t.name for t in mid.tracks]}")
        single = mido.MidiFile(ticks_per_beat=mid.ticks_per_beat)
        single.tracks.extend(tracks)
        notes = extract_notes_from(single)
    shifted = []
    for n in notes:
        pitch = min(127, max(0, n['pitch'] + shift))
        shifted.append({**n, 'pitch': pitch, 'name': pitch_to_name(pitch)})
    return shifted


notes = track_notes(MIDI_FILE, TRACK)
ticks_per_beat, _ = read_timing(MIDI_FILE)
sequence = to_sequence(notes, ticks_per_beat)

states, initial, transition = build_markov_model([sequence])
single_successor = int(((transition > 0).sum(axis=1) == 1).sum())
print(f"{len(sequence)} sounds, {len(states)} states, transition matrix {transition.shape}, "
      f"{single_successor} states with only one next state")

seed = SEED if SEED is not None else int(np.random.default_rng().integers(1_000_000))
print(f"seed: {seed}")
generated = generate(states, initial, transition, n_beats=N_BEATS, seed=seed)
label = TRACK or "all tracks"
save_midi([generated], "single_generated.mid", track_names=[label])
save_report({label: sequence}, {label: (states, initial, transition)},
            "single_model.html", title=f"Single-chain Markov model · 2 of a Kind · {label}")
print("saved single_generated.mid, single_generated.json, single_model.html")
