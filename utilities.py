import mido
from collections import defaultdict
import random

def extract_notes(midi_file):
    notes = []
    mid = mido.MidiFile(midi_file)
    for msg in mid:
        # We only care about note_on events with velocity > 0
        if msg.type == 'note_on' and msg.velocity > 0:
            notes.append(msg.note)
    return notes

def build_markov_chain(note_sequence):
    chain = defaultdict(list)
    for i in range(len(note_sequence) - 1):
        current_note = note_sequence[i]
        next_note = note_sequence[i+1]
        chain[current_note].append(next_note)
    return chain

def generate_music(chain, length=50):
    current_note = random.choice(list(chain.keys()))
    melody = [current_note]
    
    for _ in range(length):
        next_notes = chain.get(current_note)
        if not next_notes: break
        current_note = random.choice(next_notes)
        melody.append(current_note)
    return melody

def save_midi(note_sequence, filename="output.mid"):
    mid = mido.MidiFile()
    track = mido.MidiTrack()
    mid.tracks.append(track)
    
    for note in note_sequence:
        track.append(mido.Message('note_on', note=note, velocity=64, time=120))
        track.append(mido.Message('note_off', note=note, velocity=64, time=120))
    
    mid.save(filename)
