"""Read-only diagnosis of the stored EnhancedGRU estimates of the most recent learner (on a COPY of the database).

For each recent question: raw p (unrounded), the five member outputs, history_n, item key, outcome,
whether it was shown; then recomputes the estimate from the history that existed at question time
and checks it equals the stored value. Finally, an ablation on the same history: flip the last
answers and see how much p moves (what the network is sensitive to).
"""
import json, sqlite3, sys, tempfile
from pathlib import Path
sys.path.insert(0, '.')
src = Path('runtime/learning.sqlite')
copy = Path(tempfile.mkdtemp()) / 'copy.sqlite'
s = sqlite3.connect(src); d = sqlite3.connect(copy); s.backup(d); s.close(); d.close()

from axis7 import dl_shadow, learning
import os
os.environ['DECLIC_LEARNING_DB'] = str(copy)
state = dl_shadow.load()
print('model', state['status'], state.get('version'))
conn = sqlite3.connect(copy); conn.row_factory = sqlite3.Row
lid = conn.execute('SELECT learner FROM dl_predictions ORDER BY computed_at DESC LIMIT 1').fetchone()[0]
name = conn.execute('SELECT name FROM learners WHERE id=?', (lid,)).fetchone()[0]
print('learner', lid, repr(name))
rows = conn.execute('''SELECT i.id, i.seq, i.exercise, i.level, i.created_at, i.answered_at, i.correct, i.served, i.prediction,
                              d.p, d.members, d.history_n, d.status, d.reason, d.item_key, d.shown_before
                       FROM items i JOIN dl_predictions d ON d.item_id = i.id WHERE i.learner=? ORDER BY i.created_at DESC LIMIT 16''', (lid,)).fetchall()[::-1]
with learning.connect() as lc:
    print('\n#  exercise@lvl  asked                       hist  p_raw      shown  outcome  elo    recomputed_equal  members')
    for r in rows:
        served = json.loads(r['served'])
        asked = served.get('answer_label') or served.get('detail', {}).get('interval') or served.get('detail', {})
        hist = learning._history(lc, lid, before=r['created_at'])
        e = dl_shadow.estimate(hist, r['exercise'], r['level'], learning.cat.EXERCISE_BY_ID[r['exercise']]['skill'],
                               (served.get('detail') or {}).get('cents'), r['created_at'], wait=True)
        same = (e['p'] is None and r['p'] is None) or (e['p'] is not None and r['p'] is not None and abs(e['p'] - r['p']) < 1e-9)
        elo = json.loads(r['prediction']).get('p')
        mem = json.loads(r['members']) if r['members'] else None
        pstr = '' if r['p'] is None else f"{r['p']:.6f}"
        print(f"{r['seq']:<2} {r['item_key'] or '-':<13} {str(asked)[:27]:<27} {r['history_n']:<5} {pstr:<10} {r['shown_before']}      "
              f"{'' if r['correct'] is None else ('juste' if r['correct'] else 'faux '):<8} {'' if elo is None else f'{elo:.3f}':<6} {same!s:<17} {['%.4f' % m for m in mem] if mem else r['reason']}")
    # Ablation on the latest question's history
    last = rows[-1]
    hist = learning._history(lc, lid, before=last['created_at'])
    skill = learning.cat.EXERCISE_BY_ID[last['exercise']]['skill']
    def p_of(h):
        return dl_shadow.estimate(h, last['exercise'], last['level'], skill, None, last['created_at'], wait=True)['p']
    base = p_of(hist)
    print(f"\nAblation on the history of the latest question ({len(hist)} answers), base p = {base:.6f}")
    for k in (1, 3, 5, 10):
        if len(hist) >= k:
            for val in (True, False):
                h2 = [dict(x) for x in hist]
                for x in h2[-k:]:
                    x['correct'] = val
                print(f"  last {k:>2} answers all {'juste' if val else 'faux '}: p = {p_of(h2):.6f}  (delta {p_of(h2) - base:+.4f})")
    all_ok = [dict(x, correct=True) for x in hist]; all_ko = [dict(x, correct=False) for x in hist]
    print(f"  whole history juste: {p_of(all_ok):.6f}   whole history faux: {p_of(all_ko):.6f}")
    for n in (5, 10, 20, 40):
        if len(hist) >= n:
            print(f"  only the last {n} answers kept: {p_of(hist[-n:]):.6f}")
