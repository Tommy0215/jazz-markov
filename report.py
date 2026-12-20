"""Write the Markov model (initial vector + transition matrix) as a readable HTML page.

The matrices are almost all zeros, so instead of a grid each state is listed with
only the next states it can move to, their probabilities and how often each
transition was seen.
"""
from collections import Counter
from fractions import Fraction
from html import escape

NOTE_VALUES = {
    Fraction(1, 4): '16th', Fraction(1, 2): '8th', Fraction(3, 4): 'dotted 8th',
    Fraction(1): 'quarter', Fraction(3, 2): 'dotted quarter', Fraction(2): 'half',
    Fraction(3): 'dotted half', Fraction(4): 'whole',
}


def _duration_label(duration):
    d = Fraction(duration)
    beats = f"{duration} beat{'' if d <= 1 else 's'}"
    return f"{NOTE_VALUES[d]} · {beats}" if d in NOTE_VALUES else beats


def _sound_label(sound):
    return 'rest' if sound == 'rest' else ' '.join(sound.split('.'))


def _kind(sound):
    if sound == 'rest':
        return 'rest'
    return 'chord' if '.' in sound else 'note'


def _state_cell(state):
    sound, duration = state
    return (f'<span class="sound {_kind(sound)}">{escape(_sound_label(sound))}</span>'
            f'<span class="dur">{escape(_duration_label(duration))}</span>')


def _bar(p):
    return (f'<div class="bar"><div style="width:{p * 100:.1f}%"></div></div>'
            f'<span class="pct">{p * 100:.1f}%</span>')


def _staff_section(name, sequence, model):
    states, initial, transition = model
    index = {s: i for i, s in enumerate(states)}
    seen = Counter(sequence)
    pair_counts = Counter(zip(sequence, sequence[1:]))
    has_successor = {a for a, _ in pair_counts}

    out = [f'<section><h2>{escape(name.title())}</h2>',
           f'<p class="meta">{len(sequence)} events · {len(states)} states · '
           f'transition matrix {len(states)} × {len(states)}</p>']

    # Initial vector: only non-zero entries
    out.append('<h3>Initial vector</h3><p class="hint">Probability that a piece starts in each state '
               '(all other states: 0).</p><table class="init"><tr><th>State</th><th>Probability</th></tr>')
    for i in sorted(range(len(states)), key=lambda i: -initial[i]):
        if initial[i] > 0:
            out.append(f'<tr><td>{_state_cell(states[i])}</td><td>{_bar(initial[i])}</td></tr>')
    out.append('</table>')

    # Transition matrix, one block per row, most frequent states first
    out.append('<h3>Transition matrix</h3><p class="hint">Each block is one row of the matrix: '
               'from that state, the probability of each next state. States are sorted by how often '
               'they occur; zero entries are omitted.</p>')
    for state in sorted(states, key=lambda s: (-seen[s], s)):
        row = transition[index[state]]
        search = escape(f'{_sound_label(state[0])} {state[1]} {_kind(state[0])}'.lower())
        out.append(f'<details class="row" data-search="{search}"><summary>{_state_cell(state)}'
                   f'<span class="count">seen {seen[state]}×</span>'
                   f'<span class="nnext">{int((row > 0).sum())} next state'
                   f'{"" if (row > 0).sum() == 1 else "s"}</span></summary>')
        if state not in has_successor:
            out.append('<p class="note">Only appears at the end of the piece, so it has no observed '
                       'next state: this row is a copy of the initial vector.</p>')
        out.append('<table><tr><th>Next state</th><th>Probability</th><th>Count</th></tr>')
        for j in sorted(range(len(states)), key=lambda j: -row[j]):
            if row[j] > 0:
                n = pair_counts[(state, states[j])]
                out.append(f'<tr><td>{_state_cell(states[j])}</td><td>{_bar(row[j])}</td>'
                           f'<td class="num">{n if n else "–"}</td></tr>')
        out.append('</table></details>')
    out.append('</section>')
    return '\n'.join(out)


CSS = """
:root { --bg:#fafaf8; --fg:#1f2328; --muted:#6b7280; --line:#e5e7eb; --accent:#2563eb; }
* { box-sizing:border-box; }
body { margin:0; font:15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
       background:var(--bg); color:var(--fg); }
main { max-width:900px; margin:0 auto; padding:32px 20px 80px; }
h1 { font-size:24px; margin:0 0 4px; } h2 { font-size:20px; margin:40px 0 0; }
h3 { font-size:16px; margin:24px 0 4px; }
.meta, .hint { color:var(--muted); margin:2px 0 10px; } .hint { font-size:13px; }
.legend span { margin-right:10px; }
input { width:100%; padding:9px 12px; font-size:15px; border:1px solid var(--line);
        border-radius:8px; margin:16px 0 0; background:#fff; }
table { border-collapse:collapse; width:100%; margin:6px 0 10px; }
th { text-align:left; font-size:12px; color:var(--muted); font-weight:600; padding:4px 8px;
     border-bottom:1px solid var(--line); }
td { padding:5px 8px; border-bottom:1px solid var(--line); vertical-align:middle; }
td.num { text-align:right; color:var(--muted); font-variant-numeric:tabular-nums; width:60px; }
.sound { font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-weight:600;
         padding:1px 6px; border-radius:4px; margin-right:8px; }
.note { background:#e0ecff; } .chord { background:#efe5ff; } .rest { background:#eceff1; color:#555; }
p.note { background:#fff7e6; padding:6px 10px; border-radius:6px; font-size:13px; }
.dur { color:var(--muted); font-size:13px; }
.bar { display:inline-block; width:160px; height:8px; background:var(--line); border-radius:4px;
       vertical-align:middle; margin-right:8px; overflow:hidden; }
.bar div { height:100%; background:var(--accent); }
.pct { font-variant-numeric:tabular-nums; font-size:13px; }
details.row { border:1px solid var(--line); border-radius:8px; background:#fff; margin:6px 0;
              padding:6px 12px; }
details.row summary { cursor:pointer; list-style:none; display:flex; align-items:center; gap:4px; }
details.row summary::-webkit-details-marker { display:none; }
.count, .nnext { color:var(--muted); font-size:13px; } .count { margin-left:auto; }
.nnext { margin-left:12px; min-width:90px; text-align:right; }
"""

SCRIPT = """
document.getElementById('q').addEventListener('input', e => {
  const q = e.target.value.trim().toLowerCase();
  document.querySelectorAll('details.row').forEach(d => {
    d.style.display = !q || d.dataset.search.includes(q) ? '' : 'none';
  });
});
"""


def save_report(sequences, models, output_file, title='Markov model'):
    """sequences / models: {staff_name: sequence} and {staff_name: (states, initial, transition)}."""
    sections = '\n'.join(_staff_section(name, sequences[name], models[name]) for name in models)
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title><style>{CSS}</style></head>
<body><main>
<h1>{escape(title)}</h1>
<p class="meta">State = (sound, duration). Click a state to see its row of the transition matrix.</p>
<p class="legend"><span class="sound note">single note</span><span class="sound chord">chord</span>
<span class="sound rest">rest</span></p>
<input id="q" placeholder="Filter states, e.g. C4, chord, rest, 1/2">
{sections}
</main><script>{SCRIPT}</script></body></html>"""
    with open(output_file, 'w') as f:
        f.write(html)
    return output_file
