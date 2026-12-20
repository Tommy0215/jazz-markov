# Decisions
This file logs all the decisions made during the course of working on this project. The reasons/explanations/limitations are also cited.

### Using Markov model for this project
Although there are many other models that are suitable for music generations (e.g. transformers), for understading the musicalities of jazz pieces, this model gives an intuitive insights (parameters).

### Things to include in tokens
- Pitch
- Start tick (when the note is first played)
- Duration (how long the note is played for)

### Fix every to C-major scale
- When we have different pieces there are different scales (12 in total)
- This means that same note in different piece can serve different purposes
- Fixing to a single scale with help, and also makes the inspection easier
- Potential problem: transpose within a piece is not very well capture

### add the name of the pitch to the token
- add the names like "C4", "F5", etc.
- Purely for readability. Easier to check whether the code is working.

### remove the start tick
- the tick is effectively a continuous variable here, hence not useful in identifying the note object
- we just care about the order in which the notes are played

### build separate models for treble and bass clef
- Improvement(?) over the attempt on the paper, which allows 2 hands to be played at the same time
- Treble/bass cleffs are divided at the middle C (C4), which is how the cleffs are defined. However, it is not always the case that left hand plays below C4 and right hand plays above C4.
- This also assumes that the 2 sound objects (in treble and bass cleff) are independent. The chords do not necessearily match the melody, hence creating a cacophony.


