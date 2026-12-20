"""First-order Markov chain built from a MusicXML score.

State = (sound, duration):
  sound    -- a single note ('C4'), a chord ('C4.E4.G4', low to high) or 'rest'
  duration -- length in quarter notes (beats), e.g. 0.5 or 1/3
"""
import json
from fractions import Fraction
from pathlib import Path

import mido
import numpy as np
from music21 import converter, pitch

from parser import transcribe_midi


def _sound(element):
    if element.isRest:
        return 'rest'
    pitches = sorted(element.pitches, key=lambda p: p.midi)
    return '.'.join(p.nameWithOctave.replace('-', 'b') for p in pitches)  # music21 writes flats as '-'


def _duration(element):
    return str(Fraction(element.quarterLength).limit_denominator(48))


def read_sequences(musicxml_file):
    """Return {staff_name: [state, ...]} with one state sequence per staff.

    Tied notes are merged into one longer note; leading/trailing rests are dropped.
    """
    score = converter.parse(musicxml_file)
    names = ['treble', 'bass']
    sequences = {}
    for i, part in enumerate(score.parts):
        states = [(_sound(e), _duration(e)) for e in part.stripTies().recurse().notesAndRests]
        while states and states[0][0] == 'rest':
            states.pop(0)
        while states and states[-1][0] == 'rest':
            states.pop()
        sequences[names[i] if i < len(names) else f'part{i}'] = states
    return sequences


def build_markov_model(sequences):
    """Estimate a first-order Markov chain from one or more state sequences.

    Returns (states, initial, transition):
      states     -- list of states; index i is row/column i below
      initial    -- vector, initial[i] = P(a sequence starts in state i)
      transition -- matrix, transition[i, j] = P(next = j | current = i); rows sum to 1

    A state that only appears at the very end of a sequence has no observed
    successor; its row is set to the initial vector (i.e. "start a new phrase").
    """
    states = sorted({s for seq in sequences for s in seq})
    index = {s: i for i, s in enumerate(states)}
    n = len(states)

    initial = np.zeros(n)
    counts = np.zeros((n, n))
    for seq in sequences:
        if not seq:
            continue
        initial[index[seq[0]]] += 1
        for current, nxt in zip(seq, seq[1:]):
            counts[index[current], index[nxt]] += 1

    initial /= initial.sum()
    row_totals = counts.sum(axis=1, keepdims=True)
    transition = np.divide(counts, row_totals, out=np.zeros_like(counts), where=row_totals > 0)
    transition[row_totals[:, 0] == 0] = initial
    return states, initial, transition


def generate(states, initial, transition, n_beats=64, seed=None):
    """Sample states from the chain until the total duration reaches n_beats."""
    rng = np.random.default_rng(seed)
    sequence, total = [], Fraction(0)
    i = rng.choice(len(states), p=initial)
    while total < n_beats:
        sequence.append(states[i])
        total += Fraction(states[i][1])
        i = rng.choice(len(states), p=transition[i])
    return sequence


def _midi_numbers(sound):
    # 'C4.E4.Bb4' -> [60, 64, 70]; flats are written 'b', which music21 spells '-'
    return [pitch.Pitch(name[0] + name[1:].replace('b', '-')).midi for name in sound.split('.')]


def save_midi(sequences, output_file, tempo_bpm=120, velocity=80, ticks_per_beat=480,
              track_names=None, output_json=True):
    """Write state sequences to a MIDI file, one track per sequence, all starting together.

    With output_json=True (default) the saved MIDI is read back and transcribed to a
    JSON file of sound objects next to it (generated.mid -> generated.json); pass a
    path instead of True to choose the name. See parser.transcribe_midi.
    """
    mid = mido.MidiFile(ticks_per_beat=ticks_per_beat)
    for track_number, sequence in enumerate(sequences):
        track = mido.MidiTrack()
        mid.tracks.append(track)
        if track_names:
            track.append(mido.MetaMessage('track_name', name=track_names[track_number], time=0))
        if track_number == 0:
            track.append(mido.MetaMessage('set_tempo', tempo=mido.bpm2tempo(tempo_bpm), time=0))
        wait = 0  # ticks of silence to put before the next event
        for sound, duration in sequence:
            ticks = round(Fraction(duration) * ticks_per_beat)
            if sound == 'rest':
                wait += ticks
                continue
            notes = _midi_numbers(sound)
            for k, n in enumerate(notes):  # all notes of a chord start together
                track.append(mido.Message('note_on', note=n, velocity=velocity, time=wait if k == 0 else 0))
            for k, n in enumerate(notes):  # ...and end together
                track.append(mido.Message('note_off', note=n, velocity=0, time=ticks if k == 0 else 0))
            wait = 0
    mid.save(output_file)
    if output_json:
        json_file = output_json if isinstance(output_json, str) else str(Path(output_file).with_suffix('.json'))
        with open(json_file, 'w') as f:
            json.dump(transcribe_midi(output_file), f, indent=2)
    return output_file
