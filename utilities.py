import json
import mido

DRUM_CHANNEL = 9  # General MIDI percussion channel (channel 10, 0-indexed)


def extract_notes(midi_file, include_drums=False):
    """Read a MIDI file and return its notes as a list of dicts sorted by onset.

    Each note: pitch (MIDI number), start / duration in ticks and in beats,
    velocity, track index and channel.
    """
    mid = mido.MidiFile(midi_file)
    tpb = mid.ticks_per_beat
    notes = []

    for track_idx, track in enumerate(mid.tracks):
        tick = 0
        active = {}  # (channel, pitch) -> list of (start_tick, velocity), handles overlapping repeats
        for msg in track:
            tick += msg.time  # msg.time is a delta in ticks when iterating a track
            if msg.type not in ('note_on', 'note_off'):
                continue
            if msg.channel == DRUM_CHANNEL and not include_drums:
                continue
            key = (msg.channel, msg.note)
            if msg.type == 'note_on' and msg.velocity > 0:
                active.setdefault(key, []).append((tick, msg.velocity))
            elif active.get(key):  # note_off, or note_on with velocity 0
                start, velocity = active[key].pop(0)
                notes.append(_make_note(msg.note, start, tick, velocity, track_idx, msg.channel, tpb))

        # Close any notes left hanging at the end of the track
        for (channel, pitch), starts in active.items():
            for start, velocity in starts:
                notes.append(_make_note(pitch, start, tick, velocity, track_idx, channel, tpb))

    notes.sort(key=lambda n: (n['start_tick'], n['pitch']))
    return notes


def _make_note(pitch, start, end, velocity, track, channel, tpb):
    return {
        'pitch': pitch,
        'start_tick': start,
        'duration_tick': end - start,
        'start_beat': round(start / tpb, 4),
        'duration_beat': round((end - start) / tpb, 4),
        'velocity': velocity,
        'track': track,
        'channel': channel,
    }


def process_midi(midi_file, output_json=None, include_drums=False):
    """Extract the note sequence from a MIDI file, optionally saving it as JSON."""
    notes = extract_notes(midi_file, include_drums=include_drums)
    if output_json:
        with open(output_json, 'w') as f:
            json.dump(notes, f, indent=2)
    return notes
