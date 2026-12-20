import numpy as np
from parser import process_midi

process_midi("corpus/MIDI/500_miles_high-Chick-Corea_ee.mid", output_xml="b.musicxml")

from markov import read_sequences, build_markov_model

# One model per staff: initial vector + transition matrix
sequences = read_sequences("b.musicxml")
models = {staff: build_markov_model([seq]) for staff, seq in sequences.items()}

for staff, (states, initial, transition) in models.items():
    print(f"{staff}: {len(states)} states, transition matrix {transition.shape}")

from markov import generate, save_midi

# Generate 64 beats (16 bars of 4/4) per staff and save as MIDI
# New random seed each run; set SEED to a printed number to regenerate that piece
SEED = None
seed = SEED if SEED is not None else int(np.random.default_rng().integers(1_000_000))
print(f"seed: {seed}")
rng = np.random.default_rng(seed)
generated = [generate(*models[staff], n_beats=64, seed=rng) for staff in ('treble', 'bass')]
save_midi(generated, "generated.mid", tempo_bpm=120, track_names=["treble", "bass"])
print("saved generated.mid and generated.json")

from report import save_report

# Readable view of the initial vectors and transition matrices
save_report(sequences, models, "markov_model.html", title="Markov model · 2 of a Kind")
print("saved markov_model.html")
