from utilities import *

bee_notes = extract_notes("corpus/MIDI/1.mid")
bee_chain = build_markov_chain(bee_notes)
new_bee = generate_music(bee_chain)
print(new_bee)
# save_midi(new_bee)
