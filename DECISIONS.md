# Decisions
This file logs all the decisions made during the course of working on this project. The reasons/explanations are provided.

The sub-primary goal of this project is for myself to understand the musicalities of jazz pieces. Hence, my decisions are made around this goal.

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

### train the markov chain model
- Only an experimentally, too see whether my code works



