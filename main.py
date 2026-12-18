from parser import process_midi

process_midi("corpus/MIDI/2_of_a_kind_jp.mid", output_xml="b.musicxml")

from markov import read_sequences, build_markov_model

# One model per staff: initial vector + transition matrix
sequences = read_sequences("b.musicxml")
models = {staff: build_markov_model([seq]) for staff, seq in sequences.items()}

for staff, (states, initial, transition) in models.items():
    print(f"{staff}: {len(states)} states, transition matrix {transition.shape}")

from markov import generate, save_midi

# Generate 64 beats (16 bars of 4/4) per staff and save as MIDI
generated = [generate(*models[staff], n_beats=64, seed=0) for staff in ('treble', 'bass')]
save_midi(generated, "generated.mid", tempo_bpm=120)
print("saved generated.mid")
